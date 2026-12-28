from __future__ import annotations

import math
from typing import List, Optional, Sequence

from app.strategy.types import Candle


def sma(values: Sequence[float], period: int) -> List[Optional[float]]:
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if period <= 0 or n < period:
        return out
    window_sum = sum(values[:period])
    out[period - 1] = window_sum / period
    for i in range(period, n):
        window_sum += values[i] - values[i - period]
        out[i] = window_sum / period
    return out


def ema(values: Sequence[float], period: int) -> List[Optional[float]]:
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if period <= 0 or n < period:
        return out
    k = 2.0 / (period + 1.0)
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    prev = seed
    for i in range(period, n):
        prev = (values[i] - prev) * k + prev
        out[i] = prev
    return out


def smma(values: Sequence[float], period: int) -> List[Optional[float]]:
    """Smoothed Moving Average (Wilder's RMA)."""
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if period <= 0 or n < period:
        return out
    seed = sum(values[:period]) / period
    out[period - 1] = seed
    prev = seed
    for i in range(period, n):
        prev = (prev * (period - 1) + values[i]) / period
        out[i] = prev
    return out


def stdev(values: Sequence[float], period: int) -> List[Optional[float]]:
    n = len(values)
    out: List[Optional[float]] = [None] * n
    if period <= 0 or n < period:
        return out
    for i in range(period - 1, n):
        window = values[i - period + 1 : i + 1]
        mean = sum(window) / period
        var = sum((v - mean) ** 2 for v in window) / period
        out[i] = math.sqrt(var)
    return out


def true_range(candles: Sequence[Candle]) -> List[float]:
    n = len(candles)
    if n == 0:
        return []
    tr: List[float] = [candles[0].range]
    for i in range(1, n):
        c = candles[i]
        prev_close = candles[i - 1].close
        tr.append(
            max(
                c.high - c.low,
                abs(c.high - prev_close),
                abs(c.low - prev_close),
            )
        )
    return tr


def atr(candles: Sequence[Candle], period: int = 14) -> List[Optional[float]]:
    """ATR using Wilder's smoothing (RMA/SMMA)."""
    return smma(true_range(candles), period)


def cross_above(a: Sequence[Optional[float]], b: Sequence[Optional[float]], idx: int = -1) -> bool:
    """True if series a crosses above series b at idx."""
    n = len(a)
    i = idx if idx >= 0 else n + idx
    if i <= 0 or i >= n or i >= len(b):
        return False
    prev_a, curr_a = a[i - 1], a[i]
    prev_b, curr_b = b[i - 1], b[i]
    if None in (prev_a, curr_a, prev_b, curr_b):
        return False
    return prev_a <= prev_b and curr_a > curr_b  # type: ignore[operator]


def cross_below(a: Sequence[Optional[float]], b: Sequence[Optional[float]], idx: int = -1) -> bool:
    """True if series a crosses below series b at idx."""
    n = len(a)
    i = idx if idx >= 0 else n + idx
    if i <= 0 or i >= n or i >= len(b):
        return False
    prev_a, curr_a = a[i - 1], a[i]
    prev_b, curr_b = b[i - 1], b[i]
    if None in (prev_a, curr_a, prev_b, curr_b):
        return False
    return prev_a >= prev_b and curr_a < curr_b  # type: ignore[operator]


def cross_above_level(a: Sequence[Optional[float]], level: float, idx: int = -1) -> bool:
    n = len(a)
    i = idx if idx >= 0 else n + idx
    if i <= 0 or i >= n:
        return False
    prev_a, curr_a = a[i - 1], a[i]
    if prev_a is None or curr_a is None:
        return False
    return prev_a <= level and curr_a > level


def cross_below_level(a: Sequence[Optional[float]], level: float, idx: int = -1) -> bool:
    n = len(a)
    i = idx if idx >= 0 else n + idx
    if i <= 0 or i >= n:
        return False
    prev_a, curr_a = a[i - 1], a[i]
    if prev_a is None or curr_a is None:
        return False
    return prev_a >= level and curr_a < level


def find_pivot_lows(values: Sequence[Optional[float]], left: int = 2, right: int = 2) -> List[int]:
    """Return confirmed pivot low indices (no lookahead beyond right)."""
    pivots: List[int] = []
    n = len(values)
    for i in range(left, n - right):
        v = values[i]
        if v is None:
            continue
        is_low = True
        for j in range(i - left, i + right + 1):
            if j == i:
                continue
            vj = values[j]
            if vj is None or v >= vj:
                is_low = False
                break
        if is_low:
            pivots.append(i)
    return pivots


def find_pivot_highs(values: Sequence[Optional[float]], left: int = 2, right: int = 2) -> List[int]:
    """Return confirmed pivot high indices (no lookahead beyond right)."""
    pivots: List[int] = []
    n = len(values)
    for i in range(left, n - right):
        v = values[i]
        if v is None:
            continue
        is_high = True
        for j in range(i - left, i + right + 1):
            if j == i:
                continue
            vj = values[j]
            if vj is None or v <= vj:
                is_high = False
                break
        if is_high:
            pivots.append(i)
    return pivots


def bullish_divergence(
    prices: Sequence[float],
    indicator: Sequence[Optional[float]],
    lookback: int = 30,
) -> bool:
    """Indicator makes a higher low while price makes a lower low (using recent pivot lows)."""
    start = max(0, len(prices) - lookback)
    p_pivots = find_pivot_lows(prices[start:], left=1, right=1)
    if len(p_pivots) < 2:
        return False
    i1, i2 = start + p_pivots[-2], start + p_pivots[-1]
    ind1, ind2 = indicator[i1], indicator[i2]
    if ind1 is None or ind2 is None:
        return False
    return prices[i2] < prices[i1] and ind2 > ind1


def bearish_divergence(
    prices: Sequence[float],
    indicator: Sequence[Optional[float]],
    lookback: int = 30,
) -> bool:
    """Indicator makes a lower high while price makes a higher high (using recent pivot highs)."""
    start = max(0, len(prices) - lookback)
    p_pivots = find_pivot_highs(prices[start:], left=1, right=1)
    if len(p_pivots) < 2:
        return False
    i1, i2 = start + p_pivots[-2], start + p_pivots[-1]
    ind1, ind2 = indicator[i1], indicator[i2]
    if ind1 is None or ind2 is None:
        return False
    return prices[i2] > prices[i1] and ind2 < ind1


def trend_direction_ema50(candles: Sequence[Candle]) -> Optional[str]:
    """
    Spec rule: CALL trend = close > EMA 50 and EMA 50 rising.
    PUT trend = close < EMA 50 and EMA 50 falling.
    """
    closes = [c.close for c in candles]
    e50 = ema(closes, 50)
    if len(e50) < 2 or e50[-1] is None or e50[-2] is None:
        return None
    if closes[-1] > e50[-1] and e50[-1] > e50[-2]:
        return "UP"
    if closes[-1] < e50[-1] and e50[-1] < e50[-2]:
        return "DOWN"
    return None
