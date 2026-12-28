from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple

from app.strategy.math_utils import (
    atr,
    bearish_divergence,
    bullish_divergence,
    cross_above,
    cross_above_level,
    cross_below,
    cross_below_level,
    ema,
    sma,
    smma,
    stdev,
    trend_direction_ema50,
    true_range,
)
from app.strategy.types import Candle, Direction, RuleResult


def _apply_trend_filter(
    direction: Optional[Direction],
    candles: Sequence[Candle],
    with_trend: bool,
) -> Optional[Direction]:
    if direction is None or not with_trend:
        return direction
    trend = trend_direction_ema50(candles)
    if direction == Direction.CALL and trend != "UP":
        return None
    if direction == Direction.PUT and trend != "DOWN":
        return None
    return direction


def _make_result(
    rule_id: str,
    direction: Optional[Direction],
    candles: Sequence[Candle],
    with_trend: bool,
    reason: str = "",
) -> RuleResult:
    filtered = _apply_trend_filter(direction, candles, with_trend)
    if filtered is None:
        return RuleResult(rule_id=rule_id, direction=None, reason="no signal or blocked by trend filter")
    return RuleResult(rule_id=rule_id, direction=filtered, reason=reason)


# ---------------------------------------------------------------------------
# Indicator series calculations
# ---------------------------------------------------------------------------

def calc_rsi(closes: Sequence[float], period: int = 14) -> List[Optional[float]]:
    n = len(closes)
    out: List[Optional[float]] = [None] * n
    if period <= 0 or n <= period:
        return out
    gains = [0.0] * (n - 1)
    losses = [0.0] * (n - 1)
    for i in range(1, n):
        diff = closes[i] - closes[i - 1]
        if diff > 0:
            gains[i - 1] = diff
        else:
            losses[i - 1] = -diff
    avg_g = sum(gains[:period]) / period
    avg_l = sum(losses[:period]) / period
    out[period] = 100.0 if avg_l == 0 else 100.0 - (100.0 / (1.0 + avg_g / avg_l))
    for i in range(period, n - 1):
        avg_g = (avg_g * (period - 1) + gains[i]) / period
        avg_l = (avg_l * (period - 1) + losses[i]) / period
        out[i + 1] = 100.0 if avg_l == 0 else 100.0 - (100.0 / (1.0 + avg_g / avg_l))
    return out


def calc_macd(
    closes: Sequence[float], fast: int = 12, slow: int = 26, signal_period: int = 9
) -> Tuple[List[Optional[float]], List[Optional[float]], List[Optional[float]]]:
    n = len(closes)
    ef = ema(closes, fast)
    es = ema(closes, slow)
    macd_line: List[Optional[float]] = [None] * n
    valid_vals: List[float] = []
    valid_idxs: List[int] = []
    for i in range(n):
        if ef[i] is not None and es[i] is not None:
            v = ef[i] - es[i]  # type: ignore[operator]
            macd_line[i] = v
            valid_vals.append(v)
            valid_idxs.append(i)
    sig_compact = ema(valid_vals, signal_period)
    signal_line: List[Optional[float]] = [None] * n
    hist: List[Optional[float]] = [None] * n
    for idx, sv in zip(valid_idxs, sig_compact):
        signal_line[idx] = sv
        if sv is not None and macd_line[idx] is not None:
            hist[idx] = macd_line[idx] - sv  # type: ignore[operator]
    return macd_line, signal_line, hist


def calc_bollinger(
    closes: Sequence[float], period: int = 20, mult: float = 2.0
) -> Tuple[List[Optional[float]], List[Optional[float]], List[Optional[float]]]:
    mid = sma(closes, period)
    sd = stdev(closes, period)
    upper: List[Optional[float]] = [None] * len(closes)
    lower: List[Optional[float]] = [None] * len(closes)
    for i in range(len(closes)):
        if mid[i] is not None and sd[i] is not None:
            upper[i] = mid[i] + mult * sd[i]  # type: ignore[operator]
            lower[i] = mid[i] - mult * sd[i]  # type: ignore[operator]
    return upper, mid, lower


def calc_stochastic(
    candles: Sequence[Candle], k_period: int = 14, k_smooth: int = 3, d_smooth: int = 3
) -> Tuple[List[Optional[float]], List[Optional[float]]]:
    n = len(candles)
    raw_k: List[Optional[float]] = [None] * n
    for i in range(k_period - 1, n):
        window = candles[i - k_period + 1 : i + 1]
        ll = min(c.low for c in window)
        hh = max(c.high for c in window)
        raw_k[i] = 50.0 if hh == ll else 100.0 * (candles[i].close - ll) / (hh - ll)
    # Smooth %K
    k_vals = [v for v in raw_k if v is not None]
    k_idxs = [i for i, v in enumerate(raw_k) if v is not None]
    k_sm_compact = sma(k_vals, k_smooth)
    k_line: List[Optional[float]] = [None] * n
    for idx, kv in zip(k_idxs, k_sm_compact):
        k_line[idx] = kv
    d_vals = [v for v in k_line if v is not None]
    d_idxs = [i for i, v in enumerate(k_line) if v is not None]
    d_sm_compact = sma(d_vals, d_smooth)
    d_line: List[Optional[float]] = [None] * n
    for idx, dv in zip(d_idxs, d_sm_compact):
        d_line[idx] = dv
    return k_line, d_line


def calc_cci(candles: Sequence[Candle], period: int = 20) -> List[Optional[float]]:
    n = len(candles)
    tp = [(c.high + c.low + c.close) / 3.0 for c in candles]
    mid = sma(tp, period)
    out: List[Optional[float]] = [None] * n
    for i in range(period - 1, n):
        m = mid[i]
        if m is None:
            continue
        md = sum(abs(tp[j] - m) for j in range(i - period + 1, i + 1)) / period
        out[i] = 0.0 if md == 0.0 else (tp[i] - m) / (0.015 * md)
    return out


def calc_parabolic_sar(
    candles: Sequence[Candle], step: float = 0.02, max_step: float = 0.2
) -> Tuple[List[float], List[bool]]:
    """Returns (sar_values, is_uptrend_list)."""
    n = len(candles)
    if n == 0:
        return [], []
    sar = [0.0] * n
    is_up = [True] * n
    uptrend = True if n < 2 else (candles[1].close >= candles[0].close)
    ep = candles[0].high if uptrend else candles[0].low
    af = step
    sar[0] = candles[0].low if uptrend else candles[0].high
    is_up[0] = uptrend

    for i in range(1, n):
        prev_sar = sar[i - 1]
        cur_sar = prev_sar + af * (ep - prev_sar)
        if uptrend:
            if i >= 2:
                cur_sar = min(cur_sar, candles[i - 1].low, candles[i - 2].low)
            else:
                cur_sar = min(cur_sar, candles[i - 1].low)
            if candles[i].low < cur_sar:
                uptrend = False
                cur_sar = ep
                ep = candles[i].low
                af = step
            else:
                if candles[i].high > ep:
                    ep = candles[i].high
                    af = min(af + step, max_step)
        else:
            if i >= 2:
                cur_sar = max(cur_sar, candles[i - 1].high, candles[i - 2].high)
            else:
                cur_sar = max(cur_sar, candles[i - 1].high)
            if candles[i].high > cur_sar:
                uptrend = True
                cur_sar = ep
                ep = candles[i].high
                af = step
            else:
                if candles[i].low < ep:
                    ep = candles[i].low
                    af = min(af + step, max_step)
        sar[i] = cur_sar
        is_up[i] = uptrend
    return sar, is_up


def calc_adx(
    candles: Sequence[Candle], period: int = 14
) -> Tuple[List[Optional[float]], List[Optional[float]], List[Optional[float]]]:
    n = len(candles)
    if n < 2:
        return [None] * n, [None] * n, [None] * n
    tr = true_range(candles)
    plus_dm = [0.0] * n
    minus_dm = [0.0] * n
    for i in range(1, n):
        up_move = candles[i].high - candles[i - 1].high
        down_move = candles[i - 1].low - candles[i].low
        if up_move > down_move and up_move > 0:
            plus_dm[i] = up_move
        if down_move > up_move and down_move > 0:
            minus_dm[i] = down_move

    atr_s = smma(tr, period)
    pdm_s = smma(plus_dm, period)
    mdm_s = smma(minus_dm, period)
    plus_di: List[Optional[float]] = [None] * n
    minus_di: List[Optional[float]] = [None] * n
    dx_vals: List[float] = []
    dx_idxs: List[int] = []
    for i in range(n):
        if atr_s[i] is None or atr_s[i] == 0 or pdm_s[i] is None or mdm_s[i] is None:
            continue
        pdi = 100.0 * pdm_s[i] / atr_s[i]  # type: ignore[operator]
        mdi = 100.0 * mdm_s[i] / atr_s[i]  # type: ignore[operator]
        plus_di[i] = pdi
        minus_di[i] = mdi
        denom = pdi + mdi
        dx = 0.0 if denom == 0 else 100.0 * abs(pdi - mdi) / denom
        dx_vals.append(dx)
        dx_idxs.append(i)
    adx_compact = smma(dx_vals, period)
    adx_line: List[Optional[float]] = [None] * n
    for idx, av in zip(dx_idxs, adx_compact):
        adx_line[idx] = av
    return adx_line, plus_di, minus_di


def calc_alligator(
    candles: Sequence[Candle],
) -> Tuple[List[Optional[float]], List[Optional[float]], List[Optional[float]]]:
    """Returns (lips, teeth, jaw) using median price SMMA(5,3), (8,5), (13,8)."""
    n = len(candles)
    med = [(c.high + c.low) / 2.0 for c in candles]

    def _shift(series: List[Optional[float]], shift: int) -> List[Optional[float]]:
        out: List[Optional[float]] = [None] * n
        for i in range(shift, n):
            out[i] = series[i - shift]
        return out

    jaw = _shift(smma(med, 13), 8)
    teeth = _shift(smma(med, 8), 5)
    lips = _shift(smma(med, 5), 3)
    return lips, teeth, jaw


def calc_aroon(
    candles: Sequence[Candle], period: int = 14
) -> Tuple[List[Optional[float]], List[Optional[float]]]:
    n = len(candles)
    up: List[Optional[float]] = [None] * n
    down: List[Optional[float]] = [None] * n
    if n <= period:
        return up, down
    for i in range(period, n):
        window = candles[i - period : i + 1]
        max_h = max(c.high for c in window)
        min_l = min(c.low for c in window)
        # Most recent bar index reaching high/low
        idx_h = max(j for j, c in enumerate(window) if c.high == max_h)
        idx_l = max(j for j, c in enumerate(window) if c.low == min_l)
        up[i] = 100.0 * idx_h / period
        down[i] = 100.0 * idx_l / period
    return up, down


def calc_awesome_oscillator(candles: Sequence[Candle], fast: int = 5, slow: int = 34) -> List[Optional[float]]:
    med = [(c.high + c.low) / 2.0 for c in candles]
    s_fast = sma(med, fast)
    s_slow = sma(med, slow)
    out: List[Optional[float]] = [None] * len(candles)
    for i in range(len(candles)):
        if s_fast[i] is not None and s_slow[i] is not None:
            out[i] = s_fast[i] - s_slow[i]  # type: ignore[operator]
    return out


def calc_accelerator_oscillator(candles: Sequence[Candle]) -> List[Optional[float]]:
    ao = calc_awesome_oscillator(candles, 5, 34)
    vals = [v for v in ao if v is not None]
    idxs = [i for i, v in enumerate(ao) if v is not None]
    ao_sma = sma(vals, 5)
    out: List[Optional[float]] = [None] * len(candles)
    for idx, av, sv in zip(idxs, vals, ao_sma):
        if sv is not None:
            out[idx] = av - sv
    return out


def calc_bears_power(candles: Sequence[Candle], period: int = 13) -> Tuple[List[Optional[float]], List[Optional[float]]]:
    closes = [c.close for c in candles]
    e = ema(closes, period)
    out: List[Optional[float]] = [None] * len(candles)
    for i in range(len(candles)):
        if e[i] is not None:
            out[i] = candles[i].low - e[i]  # type: ignore[operator]
    return out, e


# ---------------------------------------------------------------------------
# Rule evaluators (each checks CALL and exact mirror PUT)
# ---------------------------------------------------------------------------

def eval_ac(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"ac.{rule}"
    ac = calc_accelerator_oscillator(candles)
    if len(ac) < 6 or ac[-1] is None or ac[-2] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above_level(ac, 0.0):
            d = Direction.CALL
        elif cross_below_level(ac, 0.0):
            d = Direction.PUT
    elif rule == 2:
        if ac[-3] is not None and ac[-1] > ac[-2] > ac[-3] and ac[-1] > 0:
            d = Direction.CALL
        elif ac[-4] is not None and ac[-3] is not None and ac[-1] > ac[-2] > ac[-3] > ac[-4] and ac[-1] < 0:
            d = Direction.CALL
        elif ac[-3] is not None and ac[-1] < ac[-2] < ac[-3] and ac[-1] < 0:
            d = Direction.PUT
        elif ac[-4] is not None and ac[-3] is not None and ac[-1] < ac[-2] < ac[-3] < ac[-4] and ac[-1] > 0:
            d = Direction.PUT
    elif rule == 3:
        if ac[-3] is not None and ac[-1] < 0 and ac[-2] < ac[-3] and ac[-1] > ac[-2]:
            d = Direction.CALL
        elif ac[-3] is not None and ac[-1] > 0 and ac[-2] > ac[-3] and ac[-1] < ac[-2]:
            d = Direction.PUT
    elif rule == 4:
        lows = [c.low for c in candles]
        highs = [c.high for c in candles]
        if bullish_divergence(lows, ac):
            d = Direction.CALL
        elif bearish_divergence(highs, ac):
            d = Direction.PUT
    elif rule == 5:
        if None not in ac[-6:]:
            if ac[-6] > ac[-5] > ac[-4] > ac[-3] and ac[-3] < 0 and ac[-1] > ac[-2] > ac[-3]:  # type: ignore[operator]
                d = Direction.CALL
            elif ac[-6] < ac[-5] < ac[-4] < ac[-3] and ac[-3] > 0 and ac[-1] < ac[-2] < ac[-3]:  # type: ignore[operator]
                d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"AC rule {rule}")


def eval_adx(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"adx.{rule}"
    period = int(params.get("period", 14))
    adx_l, pdi, mdi = calc_adx(candles, period)
    if len(adx_l) < 4 or adx_l[-1] is None or pdi[-1] is None or mdi[-1] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above(pdi, mdi):
            d = Direction.CALL
        elif cross_above(mdi, pdi):
            d = Direction.PUT
    elif rule == 2:
        if cross_above(pdi, mdi) and adx_l[-1] > 25:
            d = Direction.CALL
        elif cross_above(mdi, pdi) and adx_l[-1] > 25:
            d = Direction.PUT
    elif rule == 3:
        if cross_above_level(adx_l, 25.0):
            d = Direction.CALL if pdi[-1] > mdi[-1] else Direction.PUT
    elif rule == 4:
        if None not in adx_l[-4:] and adx_l[-1] > adx_l[-2] > adx_l[-3] > adx_l[-4]:  # type: ignore[operator]
            d = Direction.CALL if pdi[-1] > mdi[-1] else Direction.PUT
    elif rule == 5:
        if adx_l[-2] is not None and adx_l[-2] > 40 and adx_l[-1] < adx_l[-2]:
            if mdi[-1] > pdi[-1]:
                d = Direction.CALL
            elif pdi[-1] > mdi[-1]:
                d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"ADX rule {rule}")


def eval_alligator(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"alligator.{rule}"
    lips, teeth, jaw = calc_alligator(candles)
    closes = [c.close for c in candles]
    if len(candles) < 2 or None in (lips[-1], teeth[-1], jaw[-1], lips[-2], teeth[-2], jaw[-2]):
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above(lips, teeth):
            d = Direction.CALL
        elif cross_below(lips, teeth):
            d = Direction.PUT
    elif rule == 2:
        if cross_above(lips, jaw):
            d = Direction.CALL
        elif cross_below(lips, jaw):
            d = Direction.PUT
    elif rule == 3:
        now_up = lips[-1] > teeth[-1] > jaw[-1]  # type: ignore[operator]
        prev_up = lips[-2] > teeth[-2] > jaw[-2]  # type: ignore[operator]
        now_dn = lips[-1] < teeth[-1] < jaw[-1]  # type: ignore[operator]
        prev_dn = lips[-2] < teeth[-2] < jaw[-2]  # type: ignore[operator]
        if now_up and not prev_up:
            d = Direction.CALL
        elif now_dn and not prev_dn:
            d = Direction.PUT
    elif rule == 4:
        max_prev = max(lips[-2], teeth[-2], jaw[-2])  # type: ignore[type-var]
        max_curr = max(lips[-1], teeth[-1], jaw[-1])  # type: ignore[type-var]
        min_prev = min(lips[-2], teeth[-2], jaw[-2])  # type: ignore[type-var]
        min_curr = min(lips[-1], teeth[-1], jaw[-1])  # type: ignore[type-var]
        if closes[-2] <= max_prev and closes[-1] > max_curr:
            d = Direction.CALL
        elif closes[-2] >= min_prev and closes[-1] < min_curr:
            d = Direction.PUT
    elif rule == 5:
        c = candles[-1]
        if lips[-1] > teeth[-1] > jaw[-1] and c.low <= teeth[-1] and c.close > lips[-1]:  # type: ignore[operator]
            d = Direction.CALL
        elif lips[-1] < teeth[-1] < jaw[-1] and c.high >= teeth[-1] and c.close < lips[-1]:  # type: ignore[operator]
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"Alligator rule {rule}")


def eval_aroon(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"aroon.{rule}"
    period = int(params.get("period", 14))
    up, down = calc_aroon(candles, period)
    if len(up) < 2 or up[-1] is None or down[-1] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above(up, down):
            d = Direction.CALL
        elif cross_below(up, down):
            d = Direction.PUT
    elif rule == 2:
        if cross_above_level(up, 70.0) and down[-1] < 30.0:
            d = Direction.CALL
        elif cross_above_level(down, 70.0) and up[-1] < 30.0:
            d = Direction.PUT
    elif rule == 3:
        if up[-1] == 100.0 and (up[-2] is not None and up[-2] < 100.0):
            d = Direction.CALL
        elif down[-1] == 100.0 and (down[-2] is not None and down[-2] < 100.0):
            d = Direction.PUT
    elif rule == 4:
        osc = [None if (u is None or dn is None) else u - dn for u, dn in zip(up, down)]
        if cross_above_level(osc, 0.0):
            d = Direction.CALL
        elif cross_below_level(osc, 0.0):
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"Aroon rule {rule}")


def eval_atr_filter(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"atr.{rule}"
    period = int(params.get("period", 14))
    a = atr(candles, period)
    vals = [v for v in a if v is not None]
    idxs = [i for i, v in enumerate(a) if v is not None]
    a_sma_compact = sma(vals, 20)
    a_sma: List[Optional[float]] = [None] * len(candles)
    for idx, sv in zip(idxs, a_sma_compact):
        a_sma[idx] = sv
    if a[-1] is None or a_sma[-1] is None:
        return RuleResult(rid, is_filter=True, allow=False, reason="insufficient data")
    allow = True
    if rule == 1:
        allow = a[-1] > a_sma[-1]
    elif rule == 2:
        allow = cross_above(a, a_sma)
    elif rule == 3:
        allow = candles[-1].range <= 2.0 * a[-1]
    elif rule == 4:
        allow = 0.7 * a_sma[-1] <= a[-1] <= 1.5 * a_sma[-1]
    return RuleResult(rid, is_filter=True, allow=allow, reason=f"ATR filter rule {rule}: {'allow' if allow else 'block'}")


def eval_ao(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"ao.{rule}"
    ao = calc_awesome_oscillator(candles)
    if len(ao) < 5 or ao[-1] is None or ao[-2] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above_level(ao, 0.0):
            d = Direction.CALL
        elif cross_below_level(ao, 0.0):
            d = Direction.PUT
    elif rule == 2:
        if None not in ao[-4:]:
            if ao[-4] > 0 and ao[-3] > 0 and ao[-2] > 0 and ao[-1] > 0:  # type: ignore[operator]
                if ao[-4] > ao[-3] > ao[-2] and ao[-1] > ao[-2]:  # type: ignore[operator]
                    d = Direction.CALL
            elif ao[-4] < 0 and ao[-3] < 0 and ao[-2] < 0 and ao[-1] < 0:  # type: ignore[operator]
                if ao[-4] < ao[-3] < ao[-2] and ao[-1] < ao[-2]:  # type: ignore[operator]
                    d = Direction.PUT
    elif rule == 3:
        if ao[-3] is not None and ao[-1] < 0 and ao[-1] > ao[-2]:
            # Simplified twin-peaks check on recent negative troughs
            d = Direction.CALL if bullish_divergence([c.low for c in candles], ao) else None
        elif ao[-3] is not None and ao[-1] > 0 and ao[-1] < ao[-2]:
            d = Direction.PUT if bearish_divergence([c.high for c in candles], ao) else None
    elif rule == 4:
        if None not in ao[-4:]:
            if ao[-1] > ao[-2] > ao[-3] > ao[-4]:  # type: ignore[operator]
                d = Direction.CALL
            elif ao[-1] < ao[-2] < ao[-3] < ao[-4]:  # type: ignore[operator]
                d = Direction.PUT
    elif rule == 5:
        if bullish_divergence([c.low for c in candles], ao):
            d = Direction.CALL
        elif bearish_divergence([c.high for c in candles], ao):
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"AO rule {rule}")


def eval_bears_power(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"bears_power.{rule}"
    period = int(params.get("period", 13))
    bp, e13 = calc_bears_power(candles, period)
    if len(bp) < 5 or bp[-1] is None or bp[-2] is None or e13[-1] is None or e13[-2] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if bp[-1] < 0 and bp[-1] > bp[-2] and e13[-1] > e13[-2]:
            d = Direction.CALL
        elif bp[-1] > 0 and bp[-1] < bp[-2] and e13[-1] < e13[-2]:
            d = Direction.PUT
    elif rule == 2:
        if cross_above_level(bp, 0.0):
            d = Direction.CALL
        elif cross_below_level(bp, 0.0):
            d = Direction.PUT
    elif rule == 3:
        if bullish_divergence([c.low for c in candles], bp):
            d = Direction.CALL
        elif bearish_divergence([c.high for c in candles], bp):
            d = Direction.PUT
    elif rule == 4:
        if None not in bp[-5:]:
            if bp[-5] > bp[-4] > bp[-3] > bp[-2] and bp[-1] > bp[-2]:  # type: ignore[operator]
                d = Direction.CALL
            elif bp[-5] < bp[-4] < bp[-3] < bp[-2] and bp[-1] < bp[-2]:  # type: ignore[operator]
                d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"Bears Power rule {rule}")


def eval_bb(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"bb.{rule}"
    period = int(params.get("period", 20))
    mult = float(params.get("mult", 2.0))
    closes = [c.close for c in candles]
    upper, mid, lower = calc_bollinger(closes, period, mult)
    if len(closes) < 4 or None in (upper[-1], mid[-1], lower[-1], upper[-2], mid[-2], lower[-2]):
        return RuleResult(rid)
    c = candles[-1]
    d: Optional[Direction] = None
    if rule == 1:
        if c.low <= lower[-1]:  # type: ignore[operator]
            d = Direction.CALL
        elif c.high >= upper[-1]:  # type: ignore[operator]
            d = Direction.PUT
    elif rule == 2:
        if closes[-2] < lower[-2] and c.close > lower[-1]:  # type: ignore[operator]
            d = Direction.CALL
        elif closes[-2] > upper[-2] and c.close < upper[-1]:  # type: ignore[operator]
            d = Direction.PUT
    elif rule == 3:
        if cross_above(closes, mid):
            d = Direction.CALL
        elif cross_below(closes, mid):
            d = Direction.PUT
    elif rule == 4:
        # Breakout after squeeze (prior width at 20-bar low)
        widths = [
            None if (u is None or l is None or m is None or m == 0) else (u - l) / m
            for u, l, m in zip(upper, lower, mid)
        ]
        recent = [w for w in widths[-21:-1] if w is not None]
        if recent and widths[-2] is not None and widths[-2] <= min(recent) * 1.05:
            if closes[-1] > upper[-1]:  # type: ignore[operator]
                d = Direction.CALL
            elif closes[-1] < lower[-1]:  # type: ignore[operator]
                d = Direction.PUT
    elif rule == 5:
        if None not in (upper[-3], upper[-2], lower[-3], lower[-2], mid[-3]):
            near_up = all(candles[-k].close >= upper[-k] * 0.999 for k in (1, 2, 3))  # type: ignore[operator]
            near_dn = all(candles[-k].close <= lower[-k] * 1.001 for k in (1, 2, 3))  # type: ignore[operator]
            if near_up and mid[-1] > mid[-2]:  # type: ignore[operator]
                d = Direction.CALL
            elif near_dn and mid[-1] < mid[-2]:  # type: ignore[operator]
                d = Direction.PUT
    elif rule == 6:
        if c.low < lower[-1] and c.is_green:  # type: ignore[operator]
            d = Direction.CALL
        elif c.high > upper[-1] and c.is_red:  # type: ignore[operator]
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"BB rule {rule}")


def eval_cci(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"cci.{rule}"
    period = int(params.get("period", 20))
    cci = calc_cci(candles, period)
    if len(cci) < 5 or cci[-1] is None or cci[-2] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above_level(cci, -100.0):
            d = Direction.CALL
        elif cross_below_level(cci, 100.0):
            d = Direction.PUT
    elif rule == 2:
        if cross_above_level(cci, 0.0):
            d = Direction.CALL
        elif cross_below_level(cci, 0.0):
            d = Direction.PUT
    elif rule == 3:
        if cross_above_level(cci, 100.0):
            d = Direction.CALL
        elif cross_below_level(cci, -100.0):
            d = Direction.PUT
    elif rule == 4:
        if cci[-2] < -200.0 and cci[-1] > cci[-2]:
            d = Direction.CALL
        elif cci[-2] > 200.0 and cci[-1] < cci[-2]:
            d = Direction.PUT
    elif rule == 5:
        if bullish_divergence([c.low for c in candles], cci):
            d = Direction.CALL
        elif bearish_divergence([c.high for c in candles], cci):
            d = Direction.PUT
    elif rule == 6:
        vals = [v for v in cci if v is not None]
        idxs = [i for i, v in enumerate(cci) if v is not None]
        c_sma = sma(vals, 5)
        avg: List[Optional[float]] = [None] * len(cci)
        for idx, sv in zip(idxs, c_sma):
            avg[idx] = sv
        if cross_above(cci, avg) and cci[-1] < -100.0:
            d = Direction.CALL
        elif cross_below(cci, avg) and cci[-1] > 100.0:
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"CCI rule {rule}")


def eval_macd(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"macd.{rule}"
    fast = int(params.get("fast", 12))
    slow = int(params.get("slow", 26))
    sig_p = int(params.get("signal", 9))
    macd, sig, hist = calc_macd([c.close for c in candles], fast, slow, sig_p)
    if len(macd) < 5 or macd[-1] is None or sig[-1] is None or hist[-1] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above(macd, sig):
            d = Direction.CALL
        elif cross_below(macd, sig):
            d = Direction.PUT
    elif rule == 2:
        if cross_above(macd, sig) and macd[-1] < 0:
            d = Direction.CALL
        elif cross_below(macd, sig) and macd[-1] > 0:
            d = Direction.PUT
    elif rule == 3:
        if cross_above_level(macd, 0.0):
            d = Direction.CALL
        elif cross_below_level(macd, 0.0):
            d = Direction.PUT
    elif rule == 4:
        if cross_above_level(hist, 0.0):
            d = Direction.CALL
        elif cross_below_level(hist, 0.0):
            d = Direction.PUT
    elif rule == 5:
        if None not in hist[-5:]:
            if hist[-5] > hist[-4] > hist[-3] > hist[-2] and hist[-2] < 0 and hist[-1] > hist[-2]:  # type: ignore[operator]
                d = Direction.CALL
            elif hist[-5] < hist[-4] < hist[-3] < hist[-2] and hist[-2] > 0 and hist[-1] < hist[-2]:  # type: ignore[operator]
                d = Direction.PUT
    elif rule == 6:
        if bullish_divergence([c.low for c in candles], macd):
            d = Direction.CALL
        elif bearish_divergence([c.high for c in candles], macd):
            d = Direction.PUT
    elif rule == 7:
        if None not in hist[-4:]:
            if hist[-1] > hist[-2] > hist[-3] > hist[-4] and hist[-1] > 0:  # type: ignore[operator]
                d = Direction.CALL
            elif hist[-1] < hist[-2] < hist[-3] < hist[-4] and hist[-1] < 0:  # type: ignore[operator]
                d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"MACD rule {rule}")


def eval_ma(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    ma_type = str(params.get("type", "EMA")).upper()
    rid = f"{ma_type.lower()}.{rule}"
    closes = [c.close for c in candles]
    fn = ema if ma_type == "EMA" else sma
    f_p = int(params.get("fast", 5))
    m_p = int(params.get("middle", 20))
    s_p = int(params.get("slow", 50))
    l_p = int(params.get("longest", 100))
    F = fn(closes, f_p)
    M = fn(closes, m_p)
    S = fn(closes, s_p)
    L = fn(closes, l_p)
    if len(closes) < 4 or F[-1] is None or F[-2] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above(closes, F):
            d = Direction.CALL
        elif cross_below(closes, F):
            d = Direction.PUT
    elif rule == 2:
        if cross_above(closes, S):
            d = Direction.CALL
        elif cross_below(closes, S):
            d = Direction.PUT
    elif rule == 3:
        if F[-3] is not None:
            if F[-2] <= F[-3] and F[-1] > F[-2]:
                d = Direction.CALL
            elif F[-2] >= F[-3] and F[-1] < F[-2]:
                d = Direction.PUT
    elif rule == 4:
        if None not in F[-3:]:
            if all(closes[-k] > F[-k] for k in (1, 2, 3)):  # type: ignore[operator]
                d = Direction.CALL
            elif all(closes[-k] < F[-k] for k in (1, 2, 3)):  # type: ignore[operator]
                d = Direction.PUT
    elif rule == 5:
        c = candles[-1]
        if c.low <= F[-1] and c.close > F[-1]:
            d = Direction.CALL
        elif c.high >= F[-1] and c.close < F[-1]:
            d = Direction.PUT
    elif rule == 6 and S[-1] is not None:
        c = candles[-1]
        if c.low <= S[-1] and c.close > S[-1]:
            d = Direction.CALL
        elif c.high >= S[-1] and c.close < S[-1]:
            d = Direction.PUT
    elif rule == 7:
        if cross_above(F, M):
            d = Direction.CALL
        elif cross_below(F, M):
            d = Direction.PUT
    elif rule == 8:
        if cross_above(M, S):
            d = Direction.CALL
        elif cross_below(M, S):
            d = Direction.PUT
    elif rule == 9:
        if cross_above(F, S):
            d = Direction.CALL
        elif cross_below(F, S):
            d = Direction.PUT
    elif rule == 10:
        if cross_above(S, L):
            d = Direction.CALL
        elif cross_below(S, L):
            d = Direction.PUT
    elif rule == 11 and None not in (F[-1], M[-1], S[-1], F[-2], M[-2], S[-2]):
        if F[-1] > M[-1] > S[-1] and not (F[-2] > M[-2] > S[-2]):  # type: ignore[operator]
            d = Direction.CALL
        elif F[-1] < M[-1] < S[-1] and not (F[-2] < M[-2] < S[-2]):  # type: ignore[operator]
            d = Direction.PUT
    elif rule == 12 and None not in (F[-1], M[-1], S[-1], L[-1], F[-2], M[-2], S[-2], L[-2]):
        if F[-1] > M[-1] > S[-1] > L[-1] and not (F[-2] > M[-2] > S[-2] > L[-2]):  # type: ignore[operator]
            d = Direction.CALL
        elif F[-1] < M[-1] < S[-1] < L[-1] and not (F[-2] < M[-2] < S[-2] < L[-2]):  # type: ignore[operator]
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"{ma_type} rule {rule}")


def eval_psar(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"psar.{rule}"
    step = float(params.get("step", 0.02))
    sar, is_up = calc_parabolic_sar(candles, step=step)
    if len(sar) < 3:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if is_up[-1] and not is_up[-2]:
            d = Direction.CALL
        elif not is_up[-1] and is_up[-2]:
            d = Direction.PUT
    elif rule == 2:
        if is_up[-1] and is_up[-2] and (len(is_up) < 3 or not is_up[-3]):
            d = Direction.CALL
        elif not is_up[-1] and not is_up[-2] and (len(is_up) < 3 or is_up[-3]):
            d = Direction.PUT
    elif rule in (3, 4, 5):
        _, fast_up = calc_parabolic_sar(candles, step=0.04)
        if rule == 3:
            if fast_up[-1] and not fast_up[-2] and is_up[-1]:
                d = Direction.CALL
            elif not fast_up[-1] and fast_up[-2] and not is_up[-1]:
                d = Direction.PUT
        elif rule == 4:
            if all(is_up[-1:] + fast_up[-1:]) and (not all(is_up[-3:-1]) or not all(fast_up[-3:-1])):
                d = Direction.CALL
            elif all(not x for x in is_up[-1:] + fast_up[-1:]) and (any(is_up[-3:-1]) or any(fast_up[-3:-1])):
                d = Direction.PUT
        elif rule == 5:
            if is_up[-1] and not is_up[-2] and fast_up[-1]:
                d = Direction.CALL
            elif not is_up[-1] and is_up[-2] and not fast_up[-1]:
                d = Direction.PUT
    elif rule == 6:
        c = candles[-1]
        a = atr(candles, 14)
        tol = (a[-1] or 0.0) * 0.25
        if is_up[-1] and abs(c.low - sar[-1]) <= tol and c.is_green:
            d = Direction.CALL
        elif not is_up[-1] and abs(c.high - sar[-1]) <= tol and c.is_red:
            d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"PSAR rule {rule}")


def eval_rsi(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"rsi.{rule}"
    period = int(params.get("period", 14))
    fast_p = int(params.get("fast_period", 7))
    closes = [c.close for c in candles]
    rsi = calc_rsi(closes, period)
    if len(rsi) < 4 or rsi[-1] is None or rsi[-2] is None:
        return RuleResult(rid)
    d: Optional[Direction] = None
    if rule == 1:
        if cross_above_level(rsi, 30.0):
            d = Direction.CALL
        elif cross_below_level(rsi, 70.0):
            d = Direction.PUT
    elif rule == 2:
        if rsi[-1] < 30.0:
            d = Direction.CALL
        elif rsi[-1] > 70.0:
            d = Direction.PUT
    elif rule == 3:
        if cross_above_level(rsi, 50.0):
            d = Direction.CALL
        elif cross_below_level(rsi, 50.0):
            d = Direction.PUT
    elif rule == 4:
        trend = trend_direction_ema50(candles)
        if cross_above_level(rsi, 70.0) and trend == "UP":
            d = Direction.CALL
        elif cross_below_level(rsi, 30.0) and trend == "DOWN":
            d = Direction.PUT
    elif rule == 5:
        if bullish_divergence([c.low for c in candles], rsi):
            d = Direction.CALL
        elif bearish_divergence([c.high for c in candles], rsi):
            d = Direction.PUT
    elif rule == 6:
        trend = trend_direction_ema50(candles)
        if trend == "UP" and 40.0 <= rsi[-2] <= 50.0 and rsi[-1] > rsi[-2]:
            d = Direction.CALL
        elif trend == "DOWN" and 50.0 <= rsi[-2] <= 60.0 and rsi[-1] < rsi[-2]:
            d = Direction.PUT
    elif rule in (7, 8):
        rsi_f = calc_rsi(closes, fast_p)
        if rule == 7:
            if cross_above(rsi_f, rsi):
                d = Direction.CALL
            elif cross_below(rsi_f, rsi):
                d = Direction.PUT
        else:
            if cross_above(rsi_f, rsi) and rsi[-1] < 30.0:
                d = Direction.CALL
            elif cross_below(rsi_f, rsi) and rsi[-1] > 70.0:
                d = Direction.PUT
    return _make_result(rid, d, candles, with_trend, f"RSI rule {rule}")


def eval_stochastic(candles: Sequence[Candle], rule: int, params: Dict[str, Any], with_trend: bool) -> RuleResult:
    rid = f"stoch.{rule}"
    k, d_line = calc_stochastic(
        candles,
        k_period=int(params.get("k_period", 14)),
        k_smooth=int(params.get("k_smooth", 3)),
        d_smooth=int(params.get("d_smooth", 3)),
    )
    if len(k) < 4 or k[-1] is None or d_line[-1] is None:
        return RuleResult(rid)
    direction: Optional[Direction] = None
    if rule == 1:
        if cross_above(k, d_line):
            direction = Direction.CALL
        elif cross_below(k, d_line):
            direction = Direction.PUT
    elif rule == 2:
        if cross_above(k, d_line) and k[-1] < 20.0:
            direction = Direction.CALL
        elif cross_below(k, d_line) and k[-1] > 80.0:
            direction = Direction.PUT
    elif rule == 3:
        if cross_above_level(k, 20.0):
            direction = Direction.CALL
        elif cross_below_level(k, 80.0):
            direction = Direction.PUT
    elif rule == 4:
        if k[-1] < 20.0:
            direction = Direction.CALL
        elif k[-1] > 80.0:
            direction = Direction.PUT
    elif rule == 5:
        if cross_above_level(k, 50.0):
            direction = Direction.CALL
        elif cross_below_level(k, 50.0):
            direction = Direction.PUT
    elif rule == 6:
        if bullish_divergence([c.low for c in candles], k):
            direction = Direction.CALL
        elif bearish_divergence([c.high for c in candles], k):
            direction = Direction.PUT
    elif rule == 7:
        trend = trend_direction_ema50(candles)
        if k[-2] is not None and trend == "UP" and k[-1] > 80.0 and k[-1] > k[-2]:
            direction = Direction.CALL
        elif k[-2] is not None and trend == "DOWN" and k[-1] < 20.0 and k[-1] < k[-2]:
            direction = Direction.PUT
    elif rule == 8:
        trend = trend_direction_ema50(candles)
        if trend == "UP" and k[-2] is not None and k[-2] < 50.0 and cross_above(k, d_line):
            direction = Direction.CALL
        elif trend == "DOWN" and k[-2] is not None and k[-2] > 50.0 and cross_below(k, d_line):
            direction = Direction.PUT
    return _make_result(rid, direction, candles, with_trend, f"Stochastic rule {rule}")


INDICATOR_EVALUATORS: Dict[str, Callable[[Sequence[Candle], int, Dict[str, Any], bool], RuleResult]] = {
    "ac": eval_ac,
    "adx": eval_adx,
    "alligator": eval_alligator,
    "aroon": eval_aroon,
    "atr": eval_atr_filter,
    "ao": eval_ao,
    "bears_power": eval_bears_power,
    "bb": eval_bb,
    "cci": eval_cci,
    "ema": lambda c, r, p, t: eval_ma(c, r, {**p, "type": "EMA"}, t),
    "sma": lambda c, r, p, t: eval_ma(c, r, {**p, "type": "SMA"}, t),
    "macd": eval_macd,
    "psar": eval_psar,
    "rsi": eval_rsi,
    "stoch": eval_stochastic,
}


def evaluate_indicator_rule(
    indicator_id: str,
    rule: int,
    candles: Sequence[Candle],
    params: Optional[Dict[str, Any]] = None,
    with_trend: bool = False,
) -> RuleResult:
    key = indicator_id.lower()
    fn = INDICATOR_EVALUATORS.get(key)
    if fn is None:
        return RuleResult(rule_id=f"{key}.{rule}", reason=f"unknown indicator: {indicator_id}")
    return fn(candles, rule, params or {}, with_trend)
