from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from app.strategy.candles import CandleSequenceRule, evaluate_pattern, evaluate_sequence_rule
from app.strategy.indicators import evaluate_indicator_rule
from app.strategy.types import Candle, Direction, RuleResult, SignalEvaluation


def evaluate_setup(
    asset: str,
    period: int,
    candles: Sequence[Candle],
    indicator_rules: Optional[List[Dict[str, Any]]] = None,
    candle_sequences: Optional[List[CandleSequenceRule]] = None,
    candle_patterns: Optional[List[str]] = None,
    combine_mode: str = "AND",
    payout: Optional[int] = None,
    expiry: Optional[int] = None,
) -> SignalEvaluation:
    """
    Evaluate all selected indicator and candle rules on closed candles only.
    - Nothing selected -> NO_TRADE (direction=None).
    - Any filter rule returning allow=False blocks the signal.
    - If selected directional rules disagree -> NO_TRADE.
    - combine_mode: "AND" (all directional rules must agree) or "OR" (any fires, no disagreement).
    """
    ind_rules = indicator_rules or []
    seq_rules = candle_sequences or []
    pat_rules = candle_patterns or []

    total = len(ind_rules) + len(seq_rules) + len(pat_rules)
    candle_time = candles[-1].time if candles else 0

    if total == 0:
        return SignalEvaluation(
            asset=asset,
            period=period,
            candle_time=candle_time,
            direction=None,
            total_rules=0,
            reason="No rules selected",
            payout=payout,
            expiry=expiry,
        )

    if not candles:
        return SignalEvaluation(
            asset=asset,
            period=period,
            candle_time=0,
            direction=None,
            total_rules=total,
            reason="No candle data",
            payout=payout,
            expiry=expiry,
        )

    results: List[RuleResult] = []
    for cfg in ind_rules:
        results.append(
            evaluate_indicator_rule(
                indicator_id=cfg["indicator"],
                rule=int(cfg["rule"]),
                candles=candles,
                params=cfg.get("params"),
                with_trend=bool(cfg.get("with_trend", False)),
            )
        )
    for sr in seq_rules:
        results.append(evaluate_sequence_rule(candles, sr))
    for pat in pat_rules:
        results.append(evaluate_pattern(candles, pat))

    # Check filter rules first
    for r in results:
        if r.is_filter and not r.allow:
            return SignalEvaluation(
                asset=asset,
                period=period,
                candle_time=candle_time,
                direction=None,
                matched_rules=[],
                total_rules=total,
                reason=f"Blocked by filter {r.rule_id}: {r.reason}",
                payout=payout,
                expiry=expiry,
            )

    directional_results = [r for r in results if not r.is_filter]
    if not directional_results:
        return SignalEvaluation(
            asset=asset,
            period=period,
            candle_time=candle_time,
            direction=None,
            matched_rules=[],
            total_rules=total,
            reason="Only filter rules selected",
            payout=payout,
            expiry=expiry,
        )

    fired = [r for r in directional_results if r.direction is not None]
    if not fired:
        return SignalEvaluation(
            asset=asset,
            period=period,
            candle_time=candle_time,
            direction=None,
            matched_rules=[],
            total_rules=total,
            reason="No rules fired",
            payout=payout,
            expiry=expiry,
        )

    directions = {r.direction for r in fired}
    if len(directions) > 1:
        return SignalEvaluation(
            asset=asset,
            period=period,
            candle_time=candle_time,
            direction=None,
            matched_rules=[r.rule_id for r in fired],
            total_rules=total,
            reason="Selected rules disagree (CALL and PUT)",
            payout=payout,
            expiry=expiry,
        )

    if combine_mode.upper() == "AND" and len(fired) < len(directional_results):
        return SignalEvaluation(
            asset=asset,
            period=period,
            candle_time=candle_time,
            direction=None,
            matched_rules=[r.rule_id for r in fired],
            total_rules=total,
            reason=f"AND mode: {len(fired)} of {len(directional_results)} directional rules fired",
            payout=payout,
            expiry=expiry,
        )

    winner = next(iter(directions))
    return SignalEvaluation(
        asset=asset,
        period=period,
        candle_time=candle_time,
        direction=winner,
        matched_rules=[r.rule_id for r in fired],
        total_rules=len(directional_results),
        reason=f"Matched {len(fired)} of {len(directional_results)} rules ({combine_mode.upper()})",
        payout=payout,
        expiry=expiry,
    )
