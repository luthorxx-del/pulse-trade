from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from BinaryOptionsToolsV2.pocketoption import PocketOptionAsync

logger = logging.getLogger("pulse_trade.broker")


class BrokerNotConfiguredError(RuntimeError):
    """Raised when the demo SSID is missing."""


class BrokerAdapter:
    """
    Single abstraction layer over BinaryOptionsToolsV2.
    Phase 1: Demo-only connection, balance, payouts/markets, and candles.
    """

    def __init__(self, ssid_demo: str) -> None:
        self._ssid_demo = ssid_demo
        self._client: Optional[PocketOptionAsync] = None
        self._connected: bool = False

    @property
    def is_configured(self) -> bool:
        return bool(self._ssid_demo)

    async def connect(self) -> None:
        """Connect to Pocket Option using the Demo SSID."""
        if not self._ssid_demo:
            raise BrokerNotConfiguredError(
                "SSID_DEMO is not set. Add your Pocket Option demo SSID to .env."
            )
        if self._client is not None and self._connected:
            return

        logger.info("Connecting to Pocket Option (DEMO)...")
        self._client = PocketOptionAsync(self._ssid_demo)
        await self._client.connect()

        # Safety check: ensure we are in Demo mode
        demo = self._client.is_demo()
        if not demo:
            await self.disconnect()
            raise RuntimeError(
                "Safety block: provided SSID is not a DEMO account. "
                "Phase 1 allows Demo accounts only."
            )
        self._connected = True
        logger.info("Connected to Pocket Option (DEMO).")

    async def disconnect(self) -> None:
        """Disconnect from Pocket Option."""
        if self._client is not None:
            try:
                await self._client.disconnect()
            except Exception as exc:
                logger.warning("Error during disconnect: %s", exc)
            finally:
                self._client = None
                self._connected = False

    async def is_connected(self) -> bool:
        return self._client is not None and self._connected

    async def ensure_connected(self) -> PocketOptionAsync:
        if self._client is None or not await self.is_connected():
            await self.connect()
        assert self._client is not None
        return self._client

    async def get_status(self) -> Dict[str, Any]:
        """Return connection status, account mode, and demo balance."""
        if not self.is_configured:
            return {
                "connected": False,
                "account_mode": "DEMO",
                "balance": None,
                "error": "SSID_DEMO is not configured in .env",
            }
        try:
            client = await self.ensure_connected()
            balance = await client.balance()
            demo = client.is_demo()
            return {
                "connected": True,
                "account_mode": "DEMO" if demo else "UNKNOWN",
                "balance": balance,
                "error": None,
            }
        except Exception as exc:
            logger.error("Status check failed: %s", exc)
            return {
                "connected": False,
                "account_mode": "DEMO",
                "balance": None,
                "error": str(exc),
            }

    async def get_markets(self) -> List[Dict[str, Any]]:
        """Return active assets with live payouts."""
        client = await self.ensure_connected()
        assets = await client.active_assets()
        payouts_map = await client.payouts()

        markets: List[Dict[str, Any]] = []
        for asset in assets:
            symbol = asset.get("symbol") or asset.get("name") or ""
            payout = payouts_map.get(symbol, asset.get("payout"))
            markets.append(
                {
                    "symbol": symbol,
                    "name": asset.get("name", symbol),
                    "is_otc": "_otc" in symbol.lower() or "otc" in str(asset.get("name", "")).lower(),
                    "payout": payout,
                    "is_open": asset.get("is_open", True),
                }
            )
        return markets

    async def get_candles(
        self, asset: str, period: int = 60, offset: int = 3600
    ) -> List[Dict[str, Any]]:
        """Return historical/recent candles for an asset."""
        client = await self.ensure_connected()
        candles = await client.get_candles(asset=asset, period=period, offset=offset)
        return candles

    async def get_opened_deals(self) -> List[Dict[str, Any]]:
        """Return currently open deals for reconciliation after disconnect."""
        client = await self.ensure_connected()
        deals = await client.opened_deals()
        return list(deals) if deals else []

    async def place_demo_order(
        self,
        asset: str,
        direction: str,
        amount: float,
        duration: int,
    ) -> Dict[str, Any]:
        """Place a DEMO-only CALL/PUT order. Strictly blocked if not demo."""
        client = await self.ensure_connected()
        if not client.is_demo():
            raise RuntimeError("Safety block: refusing to place non-DEMO order.")
        d = direction.upper()
        if d == "CALL":
            trade = await client.buy(asset=asset, amount=amount, time=duration)
        elif d == "PUT":
            trade = await client.sell(asset=asset, amount=amount, time=duration)
        else:
            raise ValueError(f"Invalid direction: {direction}")
        return {"raw": str(trade), "asset": asset, "direction": d, "amount": amount, "duration": duration}
