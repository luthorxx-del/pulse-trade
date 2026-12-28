from contextlib import asynccontextmanager
import logging
import time
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from app.broker.adapter import BrokerAdapter, BrokerNotConfiguredError
from app.config import settings
from app.storage import SignalStore
from app.strategy.candles import CANDLE_PRESETS, CandleSequenceRule
from app.strategy.engine import evaluate_setup
from app.strategy.types import Candle, Direction
from app.telegram_bot import TelegramBotService
from app.trading.risk import RiskConfig, RiskManager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("pulse_trade.api")

broker = BrokerAdapter(ssid_demo=settings.ssid_demo)
signal_store = SignalStore()
risk_manager = RiskManager(RiskConfig())
tg_bot = (
    TelegramBotService(
        token=settings.telegram_bot_token,
        owner_id=settings.owner_telegram_id,
        broker=broker,
        risk=risk_manager,
        store=signal_store,
    )
    if settings.has_telegram
    else None
)


class IndicatorRuleInput(BaseModel):
    indicator: str
    rule: int
    params: Optional[Dict[str, Any]] = None
    with_trend: bool = False


class CandleSequenceInput(BaseModel):
    id: str = "custom"
    sequence: str
    direction: Direction
    timeframe: str = "M1"
    body_filter: str = "any"
    mirror: bool = True


class SignalRequest(BaseModel):
    period: int = Field(default=60, ge=5, le=86400)
    offset: int = Field(default=3600, ge=60, le=86400)
    expiry: Optional[int] = Field(default=60, ge=5, le=86400)
    indicator_rules: List[IndicatorRuleInput] = Field(default_factory=list)
    candle_sequences: List[CandleSequenceInput] = Field(default_factory=list)
    candle_patterns: List[str] = Field(default_factory=list)
    combine_mode: str = Field(default="AND", pattern="^(AND|OR|and|or)$")
    log_result: bool = True


class TradeRequest(BaseModel):
    signal_id: str
    asset: str
    direction: Direction
    expiry: int = Field(default=60, ge=5, le=86400)
    payout: int = Field(default=0, ge=0, le=100)
    signal_timestamp: Optional[float] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    if broker.is_configured:
        try:
            await broker.connect()
        except Exception as exc:
            logger.warning("Initial demo connection failed: %s", exc)
    else:
        logger.warning("SSID_DEMO not set in .env; waiting for configuration.")

    if tg_bot is not None:
        try:
            await tg_bot.start()
        except Exception as exc:
            logger.warning("Telegram bot failed to start: %s", exc)
    yield
    if tg_bot is not None:
        await tg_bot.stop()
    await broker.disconnect()


app = FastAPI(
    title="PulseTrade API (Phase 4 - Demo Auto-Trading & Telegram)",
    version="0.4.0",
    lifespan=lifespan,
)


@app.get("/health")
async def health() -> Dict[str, str]:
    return {"status": "ok", "mode": "DEMO", "phase": "4"}


@app.get("/status")
async def get_status() -> Dict[str, Any]:
    st = await broker.get_status()
    st["auto"] = risk_manager.snapshot()
    st["telegram_configured"] = settings.has_telegram
    return st


@app.get("/markets")
async def get_markets() -> Dict[str, Any]:
    try:
        markets = await broker.get_markets()
        return {"count": len(markets), "markets": markets}
    except BrokerNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Broker error: {exc}")


@app.get("/candles/{asset}")
async def get_candles(
    asset: str,
    period: int = Query(default=60, ge=5, le=86400),
    offset: int = Query(default=3600, ge=60, le=86400),
) -> Dict[str, Any]:
    try:
        candles = await broker.get_candles(asset=asset, period=period, offset=offset)
        return {
            "asset": asset,
            "period": period,
            "offset": offset,
            "count": len(candles),
            "candles": candles,
        }
    except BrokerNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Broker error: {exc}")


@app.get("/presets")
async def get_presets() -> Dict[str, Any]:
    return {
        "presets": [
            {
                "id": p.id,
                "sequence": p.sequence,
                "direction": p.direction.value,
                "timeframe": p.timeframe,
                "body_filter": p.body_filter,
                "mirror": p.mirror,
                "label": p.label,
            }
            for p in CANDLE_PRESETS
        ]
    }


@app.post("/signals/{asset}")
async def evaluate_signal(asset: str, body: SignalRequest) -> Dict[str, Any]:
    try:
        raw_candles = await broker.get_candles(
            asset=asset, period=body.period, offset=body.offset
        )
    except BrokerNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Broker error: {exc}")

    candles = [Candle.from_dict(c) for c in raw_candles]
    seq_rules = [
        CandleSequenceRule(
            id=s.id,
            sequence=s.sequence,
            direction=s.direction,
            timeframe=s.timeframe,
            body_filter=s.body_filter,
            mirror=s.mirror,
            label="custom",
        )
        for s in body.candle_sequences
    ]
    ev = evaluate_setup(
        asset=asset,
        period=body.period,
        candles=candles,
        indicator_rules=[r.model_dump() for r in body.indicator_rules],
        candle_sequences=seq_rules,
        candle_patterns=body.candle_patterns,
        combine_mode=body.combine_mode,
        expiry=body.expiry,
    )
    signal_id = signal_store.log_signal(ev) if body.log_result else None
    return {
        "id": signal_id,
        "asset": ev.asset,
        "period": ev.period,
        "candle_time": ev.candle_time,
        "direction": ev.direction.value if ev.direction else None,
        "matched_rules": ev.matched_rules,
        "total_rules": ev.total_rules,
        "reason": ev.reason,
        "expiry": ev.expiry,
    }


@app.get("/signals")
async def list_signals(
    limit: int = Query(default=50, ge=1, le=500),
    asset: Optional[str] = Query(default=None),
) -> Dict[str, Any]:
    rows = signal_store.list_signals(limit=limit, asset=asset)
    return {"count": len(rows), "signals": rows}


@app.get("/stats")
async def get_stats() -> Dict[str, Any]:
    """Phase 5 forward-test statistics and Phase 6 Real-mode unlock gate."""
    return signal_store.get_forward_test_stats()


@app.get("/real/unlock-status")
async def real_unlock_status() -> Dict[str, Any]:
    stats = signal_store.get_forward_test_stats()
    return {
        "unlocked": stats["real_mode_unlocked"],
        "reason": stats["real_mode_reason"],
        "settled_signals": stats["settled_signals"],
        "target_signals": stats["target_signals"],
        "win_rate": stats["win_rate"],
        "break_even_win_rate": stats["break_even_win_rate"],
    }


@app.get("/auto/status")
async def auto_status() -> Dict[str, Any]:
    return risk_manager.snapshot()


@app.post("/auto/start")
async def auto_start() -> Dict[str, Any]:
    risk_manager.start()
    return risk_manager.snapshot()


@app.post("/auto/stop")
async def auto_stop() -> Dict[str, Any]:
    risk_manager.stop("Stopped via API")
    return risk_manager.snapshot()


@app.post("/trades")
async def place_trade(body: TradeRequest) -> Dict[str, Any]:
    """Place a DEMO-only trade if all backend risk checks pass."""
    age = (time.time() - body.signal_timestamp) if body.signal_timestamp else 0.0
    ok, reason = risk_manager.can_place_trade(
        signal_id=body.signal_id,
        payout=body.payout,
        expiry=body.expiry,
        signal_age_sec=age,
    )
    if not ok:
        raise HTTPException(status_code=400, detail=reason)

    stake = risk_manager.current_stake()
    try:
        res = await broker.place_demo_order(
            asset=body.asset,
            direction=body.direction.value,
            amount=stake,
            duration=body.expiry,
        )
        risk_manager.record_order_placed(body.signal_id)
        return {"ok": True, "stake": stake, "order": res, "risk": risk_manager.snapshot()}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Order failed: {exc}")
