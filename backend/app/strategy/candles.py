from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from app.strategy.math_utils import atr, trend_direction_ema50
from app.strategy.types import Candle, Direction, RuleResult


@dataclass(frozen=True)
class CandleSequenceRule:
    id: str
    sequence: str  # e.g. "G G G R G" (oldest to newest; G, R, D)
    direction: Direction  # CALL (BUY) or PUT (SELL)
    timeframe: str = "M1"  # M1, M3, M5, etc.
    body_filter: str = "any"  # "any", "all_0.6_atr", "last_1.5_atr"
    mirror: bool = True
    label: str = "untested"

    def tokens(self) -> List[str]:
        return [t.strip().upper() for t in self.sequence.split() if t.strip()]

    def mirrored_tokens(self) -> List[str]:
        swap = {"G": "R", "R": "G", "D": "D"}
        return [swap.get(t, t) for t in self.tokens()]


# Section 5D presets (all labelled "untested")
CANDLE_PRESETS: List[CandleSequenceRule] = [
    CandleSequenceRule("preset_1", "G G G R G", Direction.PUT, "M3", "last_1.5_atr", True, "untested"),
    CandleSequenceRule("preset_2", "G R R R G", Direction.PUT, "M5", "last_1.5_atr", True, "untested"),
    CandleSequenceRule("preset_3", "G G R R", Direction.CALL, "M3", "all_0.6_atr", True, "untested"),
    CandleSequenceRule("preset_4", "G R R R R", Direction.CALL, "M3", "last_1.5_atr", True, "untested"),
    CandleSequenceRule("preset_5", "G G G R", Direction.CALL, "M5", "last_1.5_atr", True, "untested"),
    CandleSequenceRule("preset_6", "G G R", Direction.CALL, "M5", "last_1.5_atr", True, "untested"),
    CandleSequenceRule("preset_7", "G R R G R", Direction.CALL, "M1", "last_1.5_atr", True, "untested"),
]


def _atr_before(candles: Sequence[Candle], idx: int, period: int = 14) -> Optional[float]:
    """ATR 14 measured strictly BEFORE the candle at idx."""
    if idx < period:
        return None
    series = atr(candles[:idx], period)
    return series[-1] if series else None


def _passes_body_filter(
    candles: Sequence[Candle], start_idx: int, length: int, body_filter: str
) -> bool:
    if body_filter == "any":
        return True
    if body_filter == "last_1.5_atr":
        last_idx = start_idx + length - 1
        a = _atr_before(candles, last_idx, 14)
        if a is None or a == 0:
            return False
        return candles[last_idx].body >= 1.5 * a
    if body_filter == "all_0.6_atr":
        for offset in range(length):
            idx = start_idx + offset
            a = _atr_before(candles, idx, 14)
            if a is None or a == 0:
                return False
            if candles[idx].body < 0.6 * a:
                return False
        return True
    return False


def evaluate_sequence_rule(candles: Sequence[Candle], rule: CandleSequenceRule) -> RuleResult:
    rid = f"candle_seq.{rule.id}"
    toks = rule.tokens()
    k = len(toks)
    if k == 0 or k > 10 or len(candles) < k:
        return RuleResult(rid, reason="insufficient candles or invalid sequence length")

    start_idx = len(candles) - k
    actual = [candles[start_idx + i].color for i in range(k)]

    if actual == toks and _passes_body_filter(candles, start_idx, k, rule.body_filter):
        return RuleResult(rid, direction=rule.direction, reason=f"Matched {rule.sequence}")

    if rule.mirror:
        mtoks = rule.mirrored_tokens()
        opposite = Direction.PUT if rule.direction == Direction.CALL else Direction.CALL
        if actual == mtoks and _passes_body_filter(candles, start_idx, k, rule.body_filter):
            return RuleResult(rid, direction=opposite, reason=f"Matched mirror of {rule.sequence}")

    return RuleResult(rid, reason="sequence not matched")


# ---------------------------------------------------------------------------
# Section 5D patterns (evaluated on closed candles only)
# ---------------------------------------------------------------------------

def _is_at_level(price: float, candles: Sequence[Candle], idx: int, atr_val: float, level_type: str) -> bool:
    """'At a level' means within 0.25x ATR of the prior 20-candle high or low."""
    if idx < 20 or atr_val <= 0:
        return False
    window = candles[idx - 20 : idx]
    if level_type == "resistance":
        level = max(c.high for c in window)
    else:
        level = min(c.low for c in window)
    return abs(price - level) <= 0.25 * atr_val


def evaluate_pattern(candles: Sequence[Candle], pattern: str) -> RuleResult:
    p = pattern.lower()
    rid = f"pattern.{p}"
    n = len(candles)
    if n < 22:
        return RuleResult(rid, reason="insufficient candles (need >= 22)")

    idx = n - 1
    c = candles[idx]
    prev = candles[idx - 1]
    a = _atr_before(candles, idx, 14)
    if a is None or a == 0:
        return RuleResult(rid, reason="ATR unavailable")

    if p == "shrinking_momentum":
        # 3-4 green, each body smaller -> SELL; 3-4 red, each body smaller -> BUY
        for count in (4, 3):
            seg = candles[idx - count + 1 : idx + 1]
            if all(x.is_green for x in seg) and all(seg[i].body < seg[i - 1].body for i in range(1, count)):
                return RuleResult(rid, direction=Direction.PUT, reason=f"{count} shrinking green bodies")
            if all(x.is_red for x in seg) and all(seg[i].body < seg[i - 1].body for i in range(1, count)):
                return RuleResult(rid, direction=Direction.CALL, reason=f"{count} shrinking red bodies")
        return RuleResult(rid)

    if p == "marubozu_moderate":
        # body >= 90% of range, 1.0-1.5x ATR, breaks prior 10-candle high/low with trend
        if c.range == 0 or c.body < 0.90 * c.range:
            return RuleResult(rid)
        if not (1.0 * a <= c.body <= 1.5 * a):
            return RuleResult(rid)
        prior10 = candles[idx - 10 : idx]
        trend = trend_direction_ema50(candles)
        if c.is_red and c.close < min(x.low for x in prior10) and trend == "DOWN":
            return RuleResult(rid, direction=Direction.PUT, reason="moderate bearish marubozu breakdown")
        if c.is_green and c.close > max(x.high for x in prior10) and trend == "UP":
            return RuleResult(rid, direction=Direction.CALL, reason="moderate bullish marubozu breakout")
        return RuleResult(rid)

    if p == "marubozu_extreme":
        # body >= 90% of range, >= 2x ATR -> fade the spike
        if c.range == 0 or c.body < 0.90 * c.range or c.body < 2.0 * a:
            return RuleResult(rid)
        if c.is_green:
            return RuleResult(rid, direction=Direction.PUT, reason="fade extreme green marubozu")
        if c.is_red:
            return RuleResult(rid, direction=Direction.CALL, reason="fade extreme red marubozu")
        return RuleResult(rid)

    if p == "engulfing":
        # Red body covers prior green body at resistance -> SELL
        # Green body covers prior red body at support -> BUY
        if (
            prev.is_green
            and c.is_red
            and c.open >= prev.close
            and c.close <= prev.open
            and _is_at_level(max(c.high, prev.high), candles, idx, a, "resistance")
        ):
            return RuleResult(rid, direction=Direction.PUT, reason="bearish engulfing at resistance")
        if (
            prev.is_red
            and c.is_green
            and c.open <= prev.close
            and c.close >= prev.open
            and _is_at_level(min(c.low, prev.low), candles, idx, a, "support")
        ):
            return RuleResult(rid, direction=Direction.CALL, reason="bullish engulfing at support")
        return RuleResult(rid)

    if p == "false_breakout":
        prior10 = candles[idx - 10 : idx]
        hi10 = max(x.high for x in prior10)
        lo10 = min(x.low for x in prior10)
        if c.high > hi10 and c.close < hi10:
            return RuleResult(rid, direction=Direction.PUT, reason="false breakout above 10-candle high")
        if c.low < lo10 and c.close > lo10:
            return RuleResult(rid, direction=Direction.CALL, reason="false breakout below 10-candle low")
        return RuleResult(rid)

    if p == "tweezer":
        # "Matching" means within 0.05x ATR
        tol = 0.05 * a
        if prev.is_green and c.is_red and abs(prev.high - c.high) <= tol:
            return RuleResult(rid, direction=Direction.PUT, reason="tweezer top")
        if prev.is_red and c.is_green and abs(prev.low - c.low) <= tol:
            return RuleResult(rid, direction=Direction.CALL, reason="tweezer bottom")
        return RuleResult(rid)

    return RuleResult(rid, reason=f"unknown pattern: {pattern}")
