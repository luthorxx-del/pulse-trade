from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import List, Optional, Set, Tuple


@dataclass
class RiskConfig:
    """Backend-enforced safety settings (Sections 5, 5A, 5C)."""
    min_payout: int = 80
    max_concurrent_trades: int = 1
    max_trades_per_day: int = 15
    consecutive_losses_limit: int = 3
    loss_pause_seconds: int = 1800  # 30 minutes
    stop_loss_usd: float = 0.0  # 0 = off in DEMO only
    stop_win_usd: float = 0.0   # 0 = off in DEMO only
    max_signal_delay_sec: float = 3.0
    stake_mode: str = "fixed"  # fixed | martingale | anti_martingale
    base_stake: float = 1.0
    steps: List[float] = field(default_factory=lambda: [1.0])
    martingale_enabled: bool = False


class RiskManager:
    """
    Enforces every Demo auto-trading limit on the backend:
    - Duplicate signal_id protection
    - Max concurrent trades (default 1)
    - Minimum payout (default 80%)
    - Daily max trades (default 15)
    - Consecutive losses pause (default 3 -> 30 min)
    - Stop loss / stop win in account currency (0 = off in Demo only)
    - Signal staleness (3s, or 1s if expiry < 30s)
    - Martingale / Anti-Martingale step tracking capped by stop loss
    - Instant STOP latch
    """

    def __init__(self, config: Optional[RiskConfig] = None) -> None:
        self.config = config or RiskConfig()
        self.auto_enabled: bool = False  # Always starts OFF after restart
        self.paused_until: float = 0.0
        self.stop_reason: Optional[str] = None
        self.trades_today: int = 0
        self.open_trades: int = 0
        self.consecutive_losses: int = 0
        self.session_pnl: float = 0.0
        self.wins: int = 0
        self.losses: int = 0
        self.ties: int = 0
        self.step_index: int = 0
        self.executed_signal_ids: Set[str] = set()

    def start(self) -> None:
        self.auto_enabled = True
        self.stop_reason = None

    def stop(self, reason: str = "Stopped by user") -> None:
        self.auto_enabled = False
        self.stop_reason = reason

    def pause(self, seconds: Optional[int] = None, reason: str = "Paused by user") -> None:
        dur = seconds if seconds is not None else self.config.loss_pause_seconds
        self.paused_until = time.time() + dur
        self.stop_reason = reason

    def resume(self) -> None:
        self.paused_until = 0.0
        self.stop_reason = None

    def current_stake(self) -> float:
        if self.config.stake_mode == "fixed" or not self.config.martingale_enabled:
            return max(1.0, float(self.config.base_stake))
        steps = self.config.steps or [self.config.base_stake]
        idx = min(self.step_index, len(steps) - 1)
        return max(1.0, float(steps[idx]))

    def can_place_trade(
        self,
        signal_id: str,
        payout: int,
        expiry: int,
        signal_age_sec: float = 0.0,
        now: Optional[float] = None,
    ) -> Tuple[bool, str]:
        ts = now if now is not None else time.time()

        if not self.auto_enabled:
            return False, self.stop_reason or "Auto trading is OFF"
        if ts < self.paused_until:
            remaining = int(self.paused_until - ts)
            return False, f"Paused ({remaining}s remaining)"
        if signal_id in self.executed_signal_ids:
            return False, f"Duplicate signal_id: {signal_id}"
        if self.open_trades >= self.config.max_concurrent_trades:
            return False, "Max concurrent trades reached"
        if self.trades_today >= self.config.max_trades_per_day:
            self.stop("Max trades per day reached")
            return False, "Max trades per day reached"
        if payout < self.config.min_payout:
            return False, f"Payout {payout}% below minimum {self.config.min_payout}%"

        max_delay = 1.0 if expiry < 30 else self.config.max_signal_delay_sec
        if signal_age_sec > max_delay:
            return False, f"Signal stale ({signal_age_sec:.1f}s > {max_delay:.1f}s)"

        stake = self.current_stake()
        if self.config.stop_loss_usd > 0:
            if self.session_pnl <= -self.config.stop_loss_usd:
                self.stop("Stop loss reached")
                return False, "Stop loss reached"
            if (self.session_pnl - stake) < -self.config.stop_loss_usd:
                self.stop("Next stake would break stop loss")
                return False, "Next stake would break stop loss"

        if self.config.stop_win_usd > 0 and self.session_pnl >= self.config.stop_win_usd:
            self.stop("Stop win reached")
            return False, "Stop win reached"

        return True, "OK"

    def record_order_placed(self, signal_id: str) -> None:
        self.executed_signal_ids.add(signal_id)
        self.open_trades += 1
        self.trades_today += 1

    def record_order_result(self, outcome: str, profit: float) -> None:
        self.open_trades = max(0, self.open_trades - 1)
        self.session_pnl += profit
        o = outcome.lower()
        if o == "win":
            self.wins += 1
            self.consecutive_losses = 0
            if self.config.stake_mode == "martingale":
                self.step_index = 0
            elif self.config.stake_mode == "anti_martingale" and self.config.martingale_enabled:
                self.step_index = min(self.step_index + 1, max(0, len(self.config.steps) - 1))
        elif o == "loss":
            self.losses += 1
            self.consecutive_losses += 1
            if self.config.stake_mode == "martingale" and self.config.martingale_enabled:
                self.step_index = min(self.step_index + 1, max(0, len(self.config.steps) - 1))
            elif self.config.stake_mode == "anti_martingale":
                self.step_index = 0
            if self.consecutive_losses >= self.config.consecutive_losses_limit:
                self.pause(
                    seconds=self.config.loss_pause_seconds,
                    reason=f"Paused after {self.consecutive_losses} consecutive losses",
                )
        else:
            self.ties += 1

        if self.config.stop_loss_usd > 0 and self.session_pnl <= -self.config.stop_loss_usd:
            self.stop("Stop loss reached")
        elif self.config.stop_win_usd > 0 and self.session_pnl >= self.config.stop_win_usd:
            self.stop("Stop win reached")

    def snapshot(self) -> dict:
        return {
            "auto_enabled": self.auto_enabled,
            "stop_reason": self.stop_reason,
            "paused_until": self.paused_until,
            "trades_today": self.trades_today,
            "open_trades": self.open_trades,
            "wins": self.wins,
            "losses": self.losses,
            "ties": self.ties,
            "consecutive_losses": self.consecutive_losses,
            "session_pnl": round(self.session_pnl, 2),
            "current_stake": self.current_stake(),
            "step_index": self.step_index,
        }
