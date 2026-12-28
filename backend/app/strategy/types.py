from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Direction(str, Enum):
    CALL = "CALL"
    PUT = "PUT"


@dataclass(frozen=True)
class Candle:
    time: int
    open: float
    high: float
    low: float
    close: float

    @property
    def body(self) -> float:
        return abs(self.close - self.open)

    @property
    def range(self) -> float:
        return max(self.high - self.low, 0.0)

    @property
    def is_green(self) -> bool:
        return self.close > self.open

    @property
    def is_red(self) -> bool:
        return self.close < self.open

    @property
    def is_doji(self) -> bool:
        r = self.range
        if r == 0.0:
            return True
        return self.body < 0.10 * r

    @property
    def color(self) -> str:
        """Return 'D' for doji, 'G' for green, 'R' for red."""
        if self.is_doji:
            return "D"
        return "G" if self.is_green else "R"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Candle":
        return cls(
            time=int(data["time"]),
            open=float(data["open"]),
            high=float(data["high"]),
            low=float(data["low"]),
            close=float(data["close"]),
        )


@dataclass(frozen=True)
class RuleResult:
    rule_id: str
    direction: Optional[Direction] = None  # None for NO_TRADE or neutral filter
    is_filter: bool = False
    allow: bool = True  # For filter rules only
    reason: str = ""


@dataclass(frozen=True)
class SignalEvaluation:
    asset: str
    period: int
    candle_time: int
    direction: Optional[Direction]  # None means NO_TRADE
    matched_rules: List[str] = field(default_factory=list)
    total_rules: int = 0
    reason: str = ""
    payout: Optional[int] = None
    expiry: Optional[int] = None
