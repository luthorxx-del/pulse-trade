from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.strategy.types import SignalEvaluation

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "pulse_trade.db"


class SignalStore:
    """SQLite storage for Phase 2 signal logging (mirrors section 9 schema)."""

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS signals (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    asset TEXT NOT NULL,
                    candle_time INTEGER NOT NULL,
                    period INTEGER NOT NULL,
                    direction TEXT,
                    matched_rules TEXT NOT NULL,
                    total_rules INTEGER NOT NULL,
                    reason TEXT NOT NULL,
                    expiry INTEGER,
                    payout INTEGER,
                    outcome TEXT DEFAULT 'pending',
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            conn.commit()

    def log_signal(self, ev: SignalEvaluation) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO signals (
                    asset, candle_time, period, direction,
                    matched_rules, total_rules, reason, expiry, payout
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev.asset,
                    ev.candle_time,
                    ev.period,
                    ev.direction.value if ev.direction else None,
                    json.dumps(ev.matched_rules),
                    ev.total_rules,
                    ev.reason,
                    ev.expiry,
                    ev.payout,
                ),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_signals(self, limit: int = 50, asset: Optional[str] = None) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            if asset:
                rows = conn.execute(
                    "SELECT * FROM signals WHERE asset = ? ORDER BY id DESC LIMIT ?",
                    (asset, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM signals ORDER BY id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        result: List[Dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["matched_rules"] = json.loads(d["matched_rules"])
            result.append(d)
        return result

    def update_outcome(self, signal_id: int, outcome: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE signals SET outcome = ? WHERE id = ?",
                (outcome.lower(), signal_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def get_forward_test_stats(self, default_payout_pct: int = 80) -> Dict[str, Any]:
        with self._connect() as conn:
            rows = conn.execute("SELECT outcome, payout FROM signals").fetchall()
        total = len(rows)
        wins = sum(1 for r in rows if (r["outcome"] or "").lower() == "win")
        losses = sum(1 for r in rows if (r["outcome"] or "").lower() == "loss")
        ties = sum(1 for r in rows if (r["outcome"] or "").lower() == "tie")
        settled = wins + losses
        payouts = [r["payout"] for r in rows if r["payout"] is not None and r["payout"] > 0]
        avg_payout = (sum(payouts) / len(payouts)) if payouts else float(default_payout_pct)
        break_even = 1.0 / (1.0 + (avg_payout / 100.0))
        win_rate = (wins / settled) if settled > 0 else 0.0
        target_signals = 500
        unlocked = settled >= target_signals and win_rate > (break_even + 0.02)
        return {
            "total_signals": total,
            "settled_signals": settled,
            "target_signals": target_signals,
            "remaining_signals": max(0, target_signals - settled),
            "wins": wins,
            "losses": losses,
            "ties": ties,
            "avg_payout_pct": round(avg_payout, 2),
            "break_even_win_rate": round(break_even * 100.0, 2),
            "win_rate": round(win_rate * 100.0, 2),
            "real_mode_unlocked": unlocked,
            "real_mode_reason": (
                "Forward test passed. Typed confirmation required."
                if unlocked
                else f"Locked: need {target_signals} settled signals above {break_even * 100.0:.1f}% break-even."
            ),
        }
