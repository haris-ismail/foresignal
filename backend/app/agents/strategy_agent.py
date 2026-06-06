"""Strategy agent: decides action_type, timing, and engagement angle.

This module provides a standalone strategy evaluation function that can be
called outside the LangGraph pipeline (e.g., from the engagement service)
as well as serving as the logic backing the graph's strategy node.
"""

import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.state import ForesignalState
from app.models.engagement import ActionType, Engagement
from app.models.reputation import ReputationCapital
from app.models.signal import PlatformType

logger = logging.getLogger(__name__)

# ── Default thresholds ──────────────────────────────────────

DEFAULT_DM_THRESHOLD = 70
DEFAULT_COMMENT_THRESHOLD = 40


# ── Frequency guardrails ────────────────────────────────────


async def check_frequency_guardrails(
    db: AsyncSession,
    org_id: UUID,
    author_handle: str,
    company: str | None = None,
) -> dict:
    """Check DM / engagement frequency limits.

    Rules:
    - Max 1 DM per prospect (author_handle) per week
    - Max 3 engagements per account (company) per day

    Returns:
        dict with 'dm_allowed' and 'comment_allowed' booleans, plus reasons.
    """
    now = datetime.now(timezone.utc)
    one_week_ago = now - timedelta(days=7)
    one_day_ago = now - timedelta(days=1)

    result = {"dm_allowed": True, "comment_allowed": True, "reasons": []}

    # Check DMs to this prospect in the last week
    from app.models.signal import Signal

    dm_count_query = (
        select(func.count())
        .select_from(Engagement)
        .join(Signal, Engagement.signal_id == Signal.signal_id)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.action_type == ActionType.dm,
                Signal.author_handle == author_handle,
                Engagement.created_at >= one_week_ago,
                Engagement.state.notin_(["rejected"]),
            )
        )
    )
    dm_result = await db.execute(dm_count_query)
    dm_count = dm_result.scalar() or 0

    if dm_count >= 1:
        result["dm_allowed"] = False
        result["reasons"].append(
            f"DM limit reached: {dm_count}/1 DMs to {author_handle} this week"
        )

    # Check engagements to this account in the last day
    if company:
        account_count_query = (
            select(func.count())
            .select_from(Engagement)
            .join(Signal, Engagement.signal_id == Signal.signal_id)
            .where(
                and_(
                    Engagement.org_id == org_id,
                    Signal.company == company,
                    Engagement.created_at >= one_day_ago,
                    Engagement.state.notin_(["rejected"]),
                )
            )
        )
        account_result = await db.execute(account_count_query)
        account_count = account_result.scalar() or 0

        if account_count >= 3:
            result["dm_allowed"] = False
            result["comment_allowed"] = False
            result["reasons"].append(
                f"Account limit reached: {account_count}/3 engagements to {company} today"
            )

    return result


def calculate_timing_delay(urgency: int | None, buying_stage: str | None) -> int:
    """Calculate optimal timing delay in hours based on urgency and buying stage."""
    stage_delays = {
        "decision": 1,
        "consideration": 4,
        "awareness": 12,
        "none": 24,
    }
    base_delay = stage_delays.get(buying_stage or "none", 12)

    urgency_multiplier = {
        5: 0.25,
        4: 0.5,
        3: 1.0,
        2: 1.5,
        1: 2.0,
    }
    multiplier = urgency_multiplier.get(urgency or 1, 1.0)

    delay = int(base_delay * multiplier)
    return max(1, min(72, delay))


async def evaluate_strategy(
    db: AsyncSession,
    org_id: UUID,
    composite_score: float,
    author_handle: str,
    company: str | None = None,
    urgency: int | None = None,
    buying_stage: str | None = None,
    pain_point: str | None = None,
    intent_class: str | None = None,
    confidence: float | None = None,
    icp_config: dict | None = None,
    platform: str | None = None,
    community: str | None = None,
    account_handle: str | None = None,
) -> dict:
    """Evaluate strategy and return engagement decision, angle, and timing.

    Returns:
        dict with keys: action_type, recommended_angle, timing_delay_hours, reasons
    """
    # Extract org-level thresholds from icp_config if present
    config = icp_config or {}
    dm_threshold = config.get("dm_threshold", DEFAULT_DM_THRESHOLD)
    comment_threshold = config.get("comment_threshold", DEFAULT_COMMENT_THRESHOLD)

    # Determine base action from composite score
    if composite_score >= dm_threshold:
        action = "dm"
    elif composite_score >= comment_threshold:
        action = "comment"
    else:
        action = "ignore"

    # Override: low confidence means we should be cautious
    if (confidence is not None and confidence < 0.3) and action == "dm":
        action = "comment"

    # Check frequency guardrails for non-ignore actions
    reasons: list[str] = []
    if action != "ignore":
        guardrails = await check_frequency_guardrails(
            db, org_id, author_handle, company
        )
        if action == "dm" and not guardrails["dm_allowed"]:
            action = "comment"
            reasons.extend(guardrails["reasons"])
        if action == "comment" and not guardrails["comment_allowed"]:
            action = "ignore"
            reasons.extend(guardrails["reasons"])
        reputation = await check_reputation_guardrails(
            db,
            org_id=org_id,
            platform=platform,
            community=community,
            account_handle=account_handle,
        )
        if action == "dm" and not reputation["dm_allowed"]:
            action = "comment" if reputation["comment_allowed"] else "ignore"
            reasons.extend(reputation["reasons"])
        if action == "comment" and not reputation["comment_allowed"]:
            action = "ignore"
            reasons.extend(reputation["reasons"])

    # Calculate timing
    timing_delay_hours = calculate_timing_delay(urgency, buying_stage) if action != "ignore" else 0

    # Determine recommended angle
    recommended_angle = _build_recommended_angle(
        action, pain_point, intent_class, buying_stage
    )

    return {
        "action_type": action,
        "recommended_angle": recommended_angle,
        "timing_delay_hours": timing_delay_hours,
        "reasons": reasons,
    }


async def check_reputation_guardrails(
    db: AsyncSession,
    *,
    org_id: UUID,
    platform: str | None,
    community: str | None,
    account_handle: str | None,
) -> dict:
    """Check per-community account health before allowing outreach.

    Missing reputation records are treated as neutral so existing workflows keep
    working; once ReputationCapital is seeded or synced, it becomes an active
    throttle.
    """
    if not platform or not community or not account_handle:
        return {"dm_allowed": True, "comment_allowed": True, "reasons": []}

    try:
        platform_enum = PlatformType(platform)
    except ValueError:
        return {"dm_allowed": True, "comment_allowed": True, "reasons": []}

    now = datetime.now(timezone.utc)
    result = await db.execute(
        select(ReputationCapital).where(
            and_(
                ReputationCapital.org_id == org_id,
                ReputationCapital.platform == platform_enum,
                ReputationCapital.community == community,
                ReputationCapital.account_handle == account_handle,
            )
        )
    )
    reputation = result.scalars().first()
    if reputation is None:
        return {"dm_allowed": True, "comment_allowed": True, "reasons": []}

    reasons: list[str] = []
    dm_allowed = True
    comment_allowed = True
    if reputation.banned_until and reputation.banned_until > now:
        dm_allowed = False
        comment_allowed = False
        reasons.append(f"{account_handle} is banned in {community} until {reputation.banned_until.isoformat()}")
    if reputation.cooldown_until and reputation.cooldown_until > now:
        dm_allowed = False
        reasons.append(f"{account_handle} is cooling down in {community} until {reputation.cooldown_until.isoformat()}")
    if reputation.health_score < 35:
        dm_allowed = False
        comment_allowed = False
        reasons.append(f"{account_handle} reputation health is low ({reputation.health_score:.0f}/100)")
    elif reputation.health_score < 55:
        dm_allowed = False
        reasons.append(f"{account_handle} reputation health requires public-only engagement ({reputation.health_score:.0f}/100)")

    return {
        "dm_allowed": dm_allowed,
        "comment_allowed": comment_allowed,
        "reasons": reasons,
    }


def _build_recommended_angle(
    action: str,
    pain_point: str | None,
    intent_class: str | None,
    buying_stage: str | None,
) -> str | None:
    """Build a recommended outreach angle based on signal analysis."""
    if action == "ignore":
        return None

    parts: list[str] = []

    if pain_point:
        parts.append(f"Address their pain point: {pain_point}")

    if intent_class == "evaluating":
        parts.append("They are evaluating solutions - provide comparison insights")
    elif intent_class == "comparing":
        parts.append("They are comparing options - highlight differentiators")
    elif intent_class == "complaining":
        parts.append("They are frustrated - lead with empathy and a solution")
    elif intent_class == "planning":
        parts.append("They are planning - offer strategic guidance")

    if buying_stage == "decision":
        parts.append("Close to decision - be concise and action-oriented")
    elif buying_stage == "consideration":
        parts.append("In consideration phase - provide detailed value proposition")

    if not parts:
        parts.append("Be genuinely helpful and lead with value")

    return ". ".join(parts)
