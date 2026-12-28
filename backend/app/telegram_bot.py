from __future__ import annotations

import asyncio
import csv
import io
import logging
from typing import Optional

from app.broker.adapter import BrokerAdapter
from app.storage import SignalStore
from app.trading.risk import RiskManager

logger = logging.getLogger("pulse_trade.telegram")


class TelegramBotService:
    """
    Owner-only Telegram bot supporting:
    /status, /settings, /pause, /resume, /stop, /logs
    """

    def __init__(
        self,
        token: str,
        owner_id: int,
        broker: BrokerAdapter,
        risk: RiskManager,
        store: SignalStore,
    ) -> None:
        self.token = token
        self.owner_id = owner_id
        self.broker = broker
        self.risk = risk
        self.store = store
        self._task: Optional[asyncio.Task] = None
        self._bot = None
        self._dp = None

    def _is_owner(self, user_id: Optional[int]) -> bool:
        return user_id is not None and int(user_id) == int(self.owner_id)

    async def start(self) -> None:
        if not self.token or not self.owner_id:
            logger.info("Telegram bot not configured; skipping start.")
            return
        try:
            from aiogram import Bot, Dispatcher
            from aiogram.filters import Command
            from aiogram.types import Message
        except ImportError:
            logger.warning("aiogram not installed; Telegram bot disabled.")
            return

        self._bot = Bot(token=self.token)
        self._dp = Dispatcher()

        @self._dp.message(Command("status"))
        async def cmd_status(msg: Message) -> None:
            if not self._is_owner(msg.from_user.id if msg.from_user else None):
                return
            st = await self.broker.get_status()
            rk = self.risk.snapshot()
            text = (
                f"PulseTrade Status (DEMO)\n"
                f"Connected: {st['connected']}\n"
                f"Balance: ${st['balance'] if st['balance'] is not None else '—'}\n"
                f"Auto trading: {'ON' if rk['auto_enabled'] else 'OFF'}\n"
                f"Today W/L/T: {rk['wins']}/{rk['losses']}/{rk['ties']}\n"
                f"Trades today: {rk['trades_today']}/{self.risk.config.max_trades_per_day}\n"
                f"Session P/L: ${rk['session_pnl']:.2f}"
            )
            await msg.answer(text)

        @self._dp.message(Command("settings"))
        async def cmd_settings(msg: Message) -> None:
            if not self._is_owner(msg.from_user.id if msg.from_user else None):
                return
            c = self.risk.config
            text = (
                f"Settings (DEMO)\n"
                f"Stake mode: {c.stake_mode} (${c.base_stake:.2f})\n"
                f"Min payout: {c.min_payout}%\n"
                f"Max concurrent: {c.max_concurrent_trades}\n"
                f"Max trades/day: {c.max_trades_per_day}\n"
                f"Stop loss: ${c.stop_loss_usd:.2f} | Stop win: ${c.stop_win_usd:.2f}\n"
                f"Martingale: {'ON' if c.martingale_enabled else 'OFF'}"
            )
            await msg.answer(text)

        @self._dp.message(Command("pause"))
        async def cmd_pause(msg: Message) -> None:
            if not self._is_owner(msg.from_user.id if msg.from_user else None):
                return
            self.risk.pause(reason="Paused via Telegram /pause")
            await msg.answer("Paused new entries.")

        @self._dp.message(Command("resume"))
        async def cmd_resume(msg: Message) -> None:
            if not self._is_owner(msg.from_user.id if msg.from_user else None):
                return
            self.risk.resume()
            await msg.answer("Resumed entries.")

        @self._dp.message(Command("stop"))
        async def cmd_stop(msg: Message) -> None:
            if not self._is_owner(msg.from_user.id if msg.from_user else None):
                return
            self.risk.stop("Stopped via Telegram /stop")
            await msg.answer("Auto trading STOPPED immediately. Open trades will finish.")

        @self._dp.message(Command("logs"))
        async def cmd_logs(msg: Message) -> None:
            if not self._is_owner(msg.from_user.id if msg.from_user else None):
                return
            rows = self.store.list_signals(limit=20)
            if not rows:
                await msg.answer("No signals logged yet.")
                return
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["id", "asset", "direction", "period", "reason", "created_at"])
            for r in rows:
                w.writerow([r["id"], r["asset"], r["direction"], r["period"], r["reason"], r["created_at"]])
            await msg.answer(f"Last {len(rows)} signals (CSV):\n```\n{buf.getvalue()[:3500]}\n```")

        self._task = asyncio.create_task(self._dp.start_polling(self._bot))
        logger.info("Telegram bot polling started for owner %s", self.owner_id)

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        if self._bot:
            await self._bot.session.close()
            self._bot = None
