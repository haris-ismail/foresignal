"""Learning agent: updates scoring weights based on closed outcomes (feedback loop)."""

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization
from app.models.revenue_outcome import RevenueOutcome
from app.models.signal_score import SignalScore

logger = logging.getLogger(__name__)


async def update_scoring_weights(db: AsyncSession, org_id: str, outcome_id: str) -> dict:
    """When an outcome is recorded (especially closed-won), analyze the feature_snapshot
    from the signal's score and adjust the org's scoring weights to favor features
    that predicted revenue."""

    # Fetch the outcome
    result = await db.execute(
        select(RevenueOutcome).where(RevenueOutcome.outcome_id == outcome_id)
    )
    outcome = result.scalar_one_or_none()
    if not outcome:
        return {"status": "outcome_not_found"}

    # Fetch the signal score's feature snapshot
    result = await db.execute(
        select(SignalScore).where(SignalScore.signal_id == outcome.signal_id)
    )
    score = result.scalar_one_or_none()
    if not score:
        return {"status": "score_not_found"}

    # Fetch org scoring config
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalar_one_or_none()
    if not org:
        return {"status": "org_not_found"}

    scoring_config = org.scoring_config or {}
    weights = scoring_config.get("weights", {
        "icp_match": 0.25,
        "authority": 0.15,
        "intent": 0.30,
        "urgency": 0.15,
        "revenue": 0.15,
    })

    feature_snapshot = score.feature_snapshot or {}

    # Learning logic: if outcome was a win, increase weights for features that scored high
    # If loss, decrease weights for features that scored high
    LEARNING_RATE = 0.02  # Small delta to prevent wild swings

    if outcome.closed_status and outcome.closed_status.value == "won":
        # Identify which features contributed most (above 60% of their max)
        if feature_snapshot.get("icp_match_score", 0) > 60:
            weights["icp_match"] = min(0.50, weights["icp_match"] + LEARNING_RATE)
        if feature_snapshot.get("authority_score", 0) > 60:
            weights["authority"] = min(0.50, weights["authority"] + LEARNING_RATE)
        if feature_snapshot.get("intent_probability", 0) > 0.6:
            weights["intent"] = min(0.50, weights["intent"] + LEARNING_RATE)
        if feature_snapshot.get("urgency_weight", 0) > 0.6:
            weights["urgency"] = min(0.50, weights["urgency"] + LEARNING_RATE)
        if feature_snapshot.get("revenue_potential", 0) > 60:
            weights["revenue"] = min(0.50, weights["revenue"] + LEARNING_RATE)
    elif outcome.closed_status and outcome.closed_status.value == "lost":
        # Decrease weights for high-scoring features that didn't convert
        if feature_snapshot.get("icp_match_score", 0) > 60:
            weights["icp_match"] = max(0.05, weights["icp_match"] - LEARNING_RATE * 0.5)
        if feature_snapshot.get("authority_score", 0) > 60:
            weights["authority"] = max(0.05, weights["authority"] - LEARNING_RATE * 0.5)

    # Normalize weights to sum to 1.0
    total = sum(weights.values())
    if total > 0:
        weights = {k: round(v / total, 4) for k, v in weights.items()}

    # Store updated weights + audit log
    audit_log = scoring_config.get("audit_log", [])
    audit_log.append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "outcome_id": str(outcome_id),
        "signal_id": str(outcome.signal_id),
        "closed_status": outcome.closed_status.value if outcome.closed_status else None,
        "previous_weights": scoring_config.get("weights", {}),
        "new_weights": weights,
        "feature_snapshot": feature_snapshot,
    })
    # Keep last 100 audit entries
    audit_log = audit_log[-100:]

    scoring_config["weights"] = weights
    scoring_config["audit_log"] = audit_log
    scoring_config["last_updated"] = datetime.now(timezone.utc).isoformat()

    org.scoring_config = scoring_config
    await db.commit()

    logger.info(f"Updated scoring weights for org {org_id}: {weights}")
    return {"status": "updated", "weights": weights}


async def calculate_model_performance(db: AsyncSession, org_id: str) -> dict:
    """Calculate accuracy metrics: what % of high-scored signals produced revenue."""
    from sqlalchemy import and_, func

    # Total high-score signals (composite >= 70)
    high_score_result = await db.execute(
        select(func.count(SignalScore.score_id)).where(
            and_(
                SignalScore.org_id == org_id,
                SignalScore.composite_score >= 70,
            )
        )
    )
    total_high_score = high_score_result.scalar() or 0

    # High-score signals that resulted in meetings
    meeting_result = await db.execute(
        select(func.count(RevenueOutcome.outcome_id)).where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.meeting_scheduled == True,  # noqa: E712
                RevenueOutcome.signal_id.in_(
                    select(SignalScore.signal_id).where(
                        and_(
                            SignalScore.org_id == org_id,
                            SignalScore.composite_score >= 70,
                        )
                    )
                ),
            )
        )
    )
    meetings_from_high = meeting_result.scalar() or 0

    # High-score signals that resulted in revenue
    revenue_result = await db.execute(
        select(func.count(RevenueOutcome.outcome_id)).where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.closed_status == "won",
                RevenueOutcome.signal_id.in_(
                    select(SignalScore.signal_id).where(
                        and_(
                            SignalScore.org_id == org_id,
                            SignalScore.composite_score >= 70,
                        )
                    )
                ),
            )
        )
    )
    revenue_from_high = revenue_result.scalar() or 0

    # Total outcomes
    total_outcomes_result = await db.execute(
        select(func.count(RevenueOutcome.outcome_id)).where(
            RevenueOutcome.org_id == org_id
        )
    )
    total_outcomes = total_outcomes_result.scalar() or 0

    meeting_accuracy = (meetings_from_high / total_high_score * 100) if total_high_score > 0 else 0
    revenue_accuracy = (revenue_from_high / total_high_score * 100) if total_high_score > 0 else 0

    return {
        "total_high_score_signals": total_high_score,
        "meetings_from_high_score": meetings_from_high,
        "revenue_from_high_score": revenue_from_high,
        "total_outcomes": total_outcomes,
        "meeting_accuracy": round(meeting_accuracy, 2),
        "revenue_accuracy": round(revenue_accuracy, 2),
        "learning_active": total_outcomes >= 5,
    }
