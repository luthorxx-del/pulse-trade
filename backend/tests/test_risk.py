from __future__ import annotations

import time

from app.trading.risk import RiskConfig, RiskManager


def test_auto_starts_off_and_respects_stop():
    rm = RiskManager()
    assert rm.auto_enabled is False
    ok, _ = rm.can_place_trade("s1", payout=90, expiry=60)
    assert ok is False

    rm.start()
    ok, _ = rm.can_place_trade("s1", payout=90, expiry=60)
    assert ok is True

    rm.stop("Emergency stop")
    ok, reason = rm.can_place_trade("s2", payout=90, expiry=60)
    assert ok is False
    assert "Emergency stop" in reason


def test_duplicate_signal_id_blocked():
    rm = RiskManager()
    rm.start()
    rm.record_order_placed("sig_100")
    rm.record_order_result("win", 0.9)
    ok, reason = rm.can_place_trade("sig_100", payout=90, expiry=60)
    assert ok is False
    assert "Duplicate" in reason


def test_min_payout_and_staleness():
    rm = RiskManager(RiskConfig(min_payout=80, max_signal_delay_sec=3.0))
    rm.start()
    ok, _ = rm.can_place_trade("s1", payout=75, expiry=60)
    assert ok is False

    ok, _ = rm.can_place_trade("s2", payout=85, expiry=60, signal_age_sec=4.0)
    assert ok is False

    # Under 30s expiry requires <= 1s age
    ok, _ = rm.can_place_trade("s3", payout=85, expiry=15, signal_age_sec=1.5)
    assert ok is False


def test_consecutive_losses_pause_and_resume():
    rm = RiskManager(RiskConfig(consecutive_losses_limit=3, loss_pause_seconds=600))
    rm.start()
    for i in range(3):
        rm.record_order_placed(f"s{i}")
        rm.record_order_result("loss", -1.0)
    ok, reason = rm.can_place_trade("s4", payout=90, expiry=60, now=time.time())
    assert ok is False
    assert "Paused" in reason

    rm.resume()
    ok, _ = rm.can_place_trade("s5", payout=90, expiry=60)
    assert ok is True


def test_max_trades_per_day_and_stop_loss_caps_martingale():
    rm = RiskManager(
        RiskConfig(
            max_trades_per_day=2,
            stop_loss_usd=3.0,
            stake_mode="martingale",
            martingale_enabled=True,
            base_stake=1.0,
            steps=[1.0, 4.0],
        )
    )
    rm.start()
    rm.record_order_placed("s1")
    rm.record_order_result("loss", -1.0)
    # Next step is $4.0, which would push P/L to -$5.0 (breaks -$3.0 stop loss)
    ok, reason = rm.can_place_trade("s2", payout=90, expiry=60)
    assert ok is False
    assert "stop loss" in reason.lower()


def test_forward_test_stats_and_unlock_gate(tmp_path):
    from app.storage import SignalStore
    from app.strategy.types import Direction, SignalEvaluation

    store = SignalStore(db_path=tmp_path / "stats.db")
    for i in range(10):
        sid = store.log_signal(
            SignalEvaluation(
                asset="KESUSD_otc",
                period=60,
                candle_time=1000 + i * 60,
                direction=Direction.CALL,
                matched_rules=["rsi.2"],
                total_rules=1,
                reason="test",
                payout=92,
                expiry=60,
            )
        )
        store.update_outcome(sid, "win" if i < 6 else "loss")

    stats = store.get_forward_test_stats()
    assert stats["settled_signals"] == 10
    assert stats["wins"] == 6
    assert stats["losses"] == 4
    assert stats["win_rate"] == 60.0
    assert stats["real_mode_unlocked"] is False  # Need 500 settled signals

