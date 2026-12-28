from __future__ import annotations

from pathlib import Path
from typing import List

from app.storage import SignalStore
from app.strategy.candles import (
    CANDLE_PRESETS,
    CandleSequenceRule,
    evaluate_pattern,
    evaluate_sequence_rule,
)
from app.strategy.engine import evaluate_setup
from app.strategy.indicators import (
    calc_bollinger,
    calc_parabolic_sar,
    calc_rsi,
    evaluate_indicator_rule,
)
from app.strategy.math_utils import (
    atr,
    cross_above,
    cross_below,
    ema,
    sma,
    trend_direction_ema50,
)
from app.strategy.types import Candle, Direction


def _make_candles_from_closes(closes: List[float], spread: float = 0.5) -> List[Candle]:
    candles: List[Candle] = []
    for i, c in enumerate(closes):
        o = closes[i - 1] if i > 0 else c
        hi = max(o, c) + spread
        lo = min(o, c) - spread
        candles.append(Candle(time=1000 + i * 60, open=o, high=hi, low=lo, close=c))
    return candles


def _make_flat_candles(n: int, price: float = 100.0, body: float = 0.5, green: bool = True) -> List[Candle]:
    out: List[Candle] = []
    for i in range(n):
        if green:
            o, c = price, price + body
        else:
            o, c = price + body, price
        out.append(Candle(time=i * 60, open=o, high=max(o, c) + 0.2, low=min(o, c) - 0.2, close=c))
    return out


# ---------------------------------------------------------------------------
# Math utility tests
# ---------------------------------------------------------------------------

def test_sma_and_ema():
    vals = [1.0, 2.0, 3.0, 4.0, 5.0]
    s = sma(vals, 3)
    assert s[:2] == [None, None]
    assert s[2:] == [2.0, 3.0, 4.0]
    e = ema(vals, 3)
    assert e[2] == 2.0
    assert e[3] == 3.0
    assert e[4] == 4.0


def test_cross_above_and_below():
    a = [1.0, 2.0, 3.0, 2.0]
    b = [2.0, 2.0, 2.0, 2.5]
    assert cross_above(a, b, idx=2) is True
    assert cross_below(a, b, idx=3) is True


def test_trend_direction_ema50():
    up = _make_candles_from_closes([100.0 + i * 0.5 for i in range(60)])
    dn = _make_candles_from_closes([150.0 - i * 0.5 for i in range(60)])
    assert trend_direction_ema50(up) == "UP"
    assert trend_direction_ema50(dn) == "DOWN"


# ---------------------------------------------------------------------------
# Indicator tests (both CALL and PUT sides)
# ---------------------------------------------------------------------------

def test_rsi_rule_2_both_ways():
    oversold = _make_candles_from_closes([100.0 - i * 1.0 for i in range(25)])
    overbought = _make_candles_from_closes([100.0 + i * 1.0 for i in range(25)])
    r_call = evaluate_indicator_rule("rsi", 2, oversold)
    r_put = evaluate_indicator_rule("rsi", 2, overbought)
    assert r_call.direction == Direction.CALL
    assert r_put.direction == Direction.PUT


def test_rsi_calc_bounds():
    candles = _make_candles_from_closes([100.0 + (i % 3) for i in range(30)])
    rsi = calc_rsi([c.close for c in candles], 14)
    assert rsi[-1] is not None and 0.0 <= rsi[-1] <= 100.0


def test_ema_rule_4_both_ways():
    up = _make_candles_from_closes([100.0 + i * 1.0 for i in range(20)])
    dn = _make_candles_from_closes([100.0 - i * 1.0 for i in range(20)])
    assert evaluate_indicator_rule("ema", 4, up).direction == Direction.CALL
    assert evaluate_indicator_rule("ema", 4, dn).direction == Direction.PUT
    assert evaluate_indicator_rule("sma", 4, up).direction == Direction.CALL
    assert evaluate_indicator_rule("sma", 4, dn).direction == Direction.PUT


def test_bb_rule_1_both_ways():
    base = [100.0] * 25
    upper, mid, lower = calc_bollinger(base, 20, 2.0)
    assert upper[-1] == mid[-1] == lower[-1] == 100.0

    low_pierce = _make_candles_from_closes(base + [95.0])
    high_pierce = _make_candles_from_closes(base + [105.0])
    assert evaluate_indicator_rule("bb", 1, low_pierce).direction == Direction.CALL
    assert evaluate_indicator_rule("bb", 1, high_pierce).direction == Direction.PUT


def test_stoch_rule_4_both_ways():
    dn = _make_candles_from_closes([100.0 - i * 1.0 for i in range(25)])
    up = _make_candles_from_closes([100.0 + i * 1.0 for i in range(25)])
    assert evaluate_indicator_rule("stoch", 4, dn).direction == Direction.CALL
    assert evaluate_indicator_rule("stoch", 4, up).direction == Direction.PUT


def test_atr_filter_rule_3_blocks_spike():
    candles = _make_flat_candles(40, price=100.0, body=0.5, green=True)
    # Append normal candle (allowed)
    normal = candles + [Candle(time=40 * 60, open=100.0, high=100.6, low=99.9, close=100.5)]
    res_ok = evaluate_indicator_rule("atr", 3, normal)
    assert res_ok.is_filter and res_ok.allow is True
    # Append huge spike candle (blocked)
    spike = candles + [Candle(time=40 * 60, open=100.0, high=110.0, low=90.0, close=105.0)]
    res_block = evaluate_indicator_rule("atr", 3, spike)
    assert res_block.is_filter and res_block.allow is False


def test_psar_runs_and_returns_alignment():
    up = _make_candles_from_closes([100.0 + i * 0.5 for i in range(30)])
    sar, is_up = calc_parabolic_sar(up)
    assert len(sar) == len(up)
    assert is_up[-1] is True


def test_all_15_indicators_callable():
    candles = _make_candles_from_closes([100.0 + (i % 5) - 2 for i in range(60)])
    ids = [
        "ac", "adx", "alligator", "aroon", "atr", "ao",
        "bears_power", "bb", "cci", "ema", "sma", "macd",
        "psar", "rsi", "stoch",
    ]
    for ind in ids:
        res = evaluate_indicator_rule(ind, 1, candles)
        assert res.rule_id == f"{ind}.1"


# ---------------------------------------------------------------------------
# Candle sequence & preset tests (Section 5D)
# ---------------------------------------------------------------------------

def test_presets_all_untested():
    assert len(CANDLE_PRESETS) == 7
    assert all(p.label == "untested" for p in CANDLE_PRESETS)


def test_sequence_rule_direct_and_mirror():
    rule = CandleSequenceRule("t1", "G G R", Direction.CALL, "M1", "any", mirror=True)
    seq_call = [
        Candle(1, 10, 12, 9, 11),  # G
        Candle(2, 11, 13, 10, 12),  # G
        Candle(3, 12, 13, 10, 11),  # R
    ]
    seq_put = [
        Candle(1, 12, 13, 10, 11),  # R
        Candle(2, 11, 12, 9, 10),   # R
        Candle(3, 10, 12, 9, 11),   # G
    ]
    assert evaluate_sequence_rule(seq_call, rule).direction == Direction.CALL
    assert evaluate_sequence_rule(seq_put, rule).direction == Direction.PUT


def test_sequence_body_filter_last_1_5_atr():
    base = _make_flat_candles(20, price=100.0, body=1.0, green=True)
    # Normal last red candle (body < 1.5x ATR) -> should NOT fire
    small = base + [Candle(21 * 60, open=101.0, high=101.1, low=100.4, close=100.5)]
    rule = CandleSequenceRule("t2", "G G R", Direction.CALL, "M1", "last_1.5_atr", mirror=False)
    assert evaluate_sequence_rule(small, rule).direction is None

    # Big last red candle (body >= 1.5x ATR) -> should fire CALL
    big = base + [Candle(21 * 60, open=105.0, high=105.1, low=100.0, close=100.1)]
    assert evaluate_sequence_rule(big, rule).direction == Direction.CALL


# ---------------------------------------------------------------------------
# Candle pattern tests (Section 5D)
# ---------------------------------------------------------------------------

def test_shrinking_momentum_both_ways():
    base = _make_flat_candles(20, price=100.0, body=0.5, green=True)
    greens = base + [
        Candle(21, 100.0, 103.1, 99.9, 103.0),
        Candle(22, 103.0, 105.1, 102.9, 105.0),
        Candle(23, 105.0, 106.1, 104.9, 106.0),
    ]
    reds = base + [
        Candle(21, 106.0, 106.1, 102.9, 103.0),
        Candle(22, 103.0, 103.1, 100.9, 101.0),
        Candle(23, 101.0, 101.1, 99.9, 100.0),
    ]
    assert evaluate_pattern(greens, "shrinking_momentum").direction == Direction.PUT
    assert evaluate_pattern(reds, "shrinking_momentum").direction == Direction.CALL


def test_marubozu_extreme_both_ways():
    base = _make_flat_candles(22, price=100.0, body=0.5, green=True)
    green_spike = base + [Candle(23, 100.0, 105.0, 100.0, 105.0)]
    red_spike = base + [Candle(23, 105.0, 105.0, 100.0, 100.0)]
    assert evaluate_pattern(green_spike, "marubozu_extreme").direction == Direction.PUT
    assert evaluate_pattern(red_spike, "marubozu_extreme").direction == Direction.CALL


def test_false_breakout_both_ways():
    base = _make_flat_candles(22, price=100.0, body=0.5, green=True)
    up_fb = base + [Candle(23, 100.2, 102.0, 100.0, 100.1)]
    dn_fb = base + [Candle(23, 100.2, 100.4, 98.0, 100.3)]
    assert evaluate_pattern(up_fb, "false_breakout").direction == Direction.PUT
    assert evaluate_pattern(dn_fb, "false_breakout").direction == Direction.CALL


def test_tweezer_both_ways():
    base = _make_flat_candles(22, price=100.0, body=0.5, green=True)
    top = base + [
        Candle(23, 100.0, 102.0, 99.9, 101.5),  # G
        Candle(24, 101.5, 102.0, 99.9, 100.2),  # R matching high
    ]
    bot = base + [
        Candle(23, 101.5, 101.6, 98.0, 100.0),  # R
        Candle(24, 100.0, 101.4, 98.0, 101.2),  # G matching low
    ]
    assert evaluate_pattern(top, "tweezer").direction == Direction.PUT
    assert evaluate_pattern(bot, "tweezer").direction == Direction.CALL


# ---------------------------------------------------------------------------
# Signal engine & storage tests
# ---------------------------------------------------------------------------

def test_engine_empty_and_disagreement_and_storage(tmp_path: Path):
    candles = _make_candles_from_closes([100.0 - i * 1.0 for i in range(25)])
    # Empty rules -> NO_TRADE
    empty = evaluate_setup("EURUSD_otc", 60, candles)
    assert empty.direction is None

    # Disagreement: RSI rule 2 says CALL (oversold), custom seq says PUT
    seq_put = CandleSequenceRule("p", "R R R", Direction.PUT, "M1", "any", mirror=False)
    disagree = evaluate_setup(
        "EURUSD_otc",
        60,
        candles,
        indicator_rules=[{"indicator": "rsi", "rule": 2}],
        candle_sequences=[seq_put],
        combine_mode="OR",
    )
    assert disagree.direction is None
    assert "disagree" in disagree.reason.lower()

    # Agreement in AND mode
    seq_call = CandleSequenceRule("c", "R R R", Direction.CALL, "M1", "any", mirror=False)
    agree = evaluate_setup(
        "EURUSD_otc",
        60,
        candles,
        indicator_rules=[{"indicator": "rsi", "rule": 2}],
        candle_sequences=[seq_call],
        combine_mode="AND",
        expiry=60,
    )
    assert agree.direction == Direction.CALL
    assert len(agree.matched_rules) == 2

    # Log to SQLite
    store = SignalStore(db_path=tmp_path / "test.db")
    sid = store.log_signal(agree)
    assert sid == 1
    rows = store.list_signals()
    assert len(rows) == 1
    assert rows[0]["direction"] == "CALL"
    assert rows[0]["asset"] == "EURUSD_otc"
