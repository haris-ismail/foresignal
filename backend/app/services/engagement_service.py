"""Engagement service: manages engagement lifecycle and approval workflow."""

import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agents.message_agent import generate_outreach_message
from app.agents.strategy_agent import evaluate_strategy
from app.models.engagement import ActionType, Engagement, EngagementState
from app.models.signal import Signal
from app.models.signal_score import SignalScore
from app.schemas.engagement import EngagementListParams

logger = logging.getLogger(__name__)


# ── Create ──────────────────────────────────────────────────


async def create_engagement(
    db: AsyncSession,
    signal_id: UUID,
    org_id: UUID,
    user_id: UUID,
) -> Engagement:
    """Create an engagement from a signal.

    Runs the strategy agent to decide action_type, then the message agent
    to generate outreach content. Creates the engagement in 'queued' state.

    Raises:
        ValueError: if signal not found or not owned by org.
    """
    # Fetch signal
    signal_result = await db.execute(
        select(Signal).where(
            and_(Signal.signal_id == signal_id, Signal.org_id == org_id)
        )
    )
    signal = signal_result.scalars().first()
    if signal is None:
        raise ValueError(f"Signal {signal_id} not found for org {org_id}")

    # Fetch signal score if available
    score_result = await db.execute(
        select(SignalScore).where(SignalScore.signal_id == signal_id)
    )
    signal_score = score_result.scalars().first()

    composite_score = signal_score.composite_score if signal_score else 0.0
    intent_class = (
        signal_score.llm_extraction.get("intent_class")
        if signal_score and signal_score.llm_extraction
        else None
    )
    buying_stage = (
        signal_score.llm_extraction.get("buying_stage")
        if signal_score and signal_score.llm_extraction
        else None
    )
    pain_point = (
        signal_score.llm_extraction.get("pain_point")
        if signal_score and signal_score.llm_extraction
        else None
    )
    urgency = (
        signal_score.llm_extraction.get("urgency")
        if signal_score and signal_score.llm_extraction
        else None
    )
    confidence = (
        signal_score.llm_extraction.get("confidence")
        if signal_score and signal_score.llm_extraction
        else None
    )

    # Fetch org for config
    from app.models.organization import Organization

    org_result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = org_result.scalars().first()
    icp_config = org.icp_config if org else None
    org_name = org.name if org else None

    # Run strategy evaluation
    strategy = await evaluate_strategy(
        db=db,
        org_id=org_id,
        composite_score=composite_score,
        author_handle=signal.author_handle,
        company=signal.company,
        urgency=urgency,
        buying_stage=buying_stage,
        pain_point=pain_point,
        intent_class=intent_class,
        confidence=confidence,
        icp_config=icp_config,
        platform=signal.platform.value if hasattr(signal.platform, "value") else str(signal.platform),
        community=(signal.platform_metadata or {}).get("subreddit"),
        account_handle=(icp_config or {}).get("outreach_account_handle"),
    )

    action_type_str = strategy["action_type"]
    recommended_angle = strategy["recommended_angle"]

    # Map to ActionType enum
    try:
        action_enum = ActionType(action_type_str)
    except ValueError:
        action_enum = ActionType.ignore

    # Generate message for non-ignore actions
    content_generated = None
    message_quality = None
    guardrail_snapshot: dict | None = None

    if action_enum != ActionType.ignore:
        msg_result = await generate_outreach_message(
            signal_content=signal.content,
            platform=signal.platform.value,
            action_type=action_type_str,
            pain_point=pain_point,
            recommended_angle=recommended_angle,
            intent_class=intent_class,
            buying_stage=buying_stage,
            prospect_name=signal.author_handle,
            org_name=org_name,
            source_url=signal.url,
            required_citation=(
                signal_score.explainability.get("receipts", [{}])[0].get("evidence_quote")
                if signal_score and signal_score.explainability and signal_score.explainability.get("receipts")
                else None
            ),
        )
        content_generated = msg_result.get("generated_message")
        message_quality = msg_result.get("message_quality_score")
        guardrail = msg_result.get("guardrail") or {}
        if guardrail:
            guardrail_snapshot = {
                "passed": bool(guardrail.get("passed")),
                "citation_detected": guardrail.get("citation_detected"),
                "citation_required": guardrail.get("citation_required"),
                "braintrust_configured": guardrail.get("braintrust_configured"),
                "eval_score": guardrail.get("eval_score"),
                "eval_reason": guardrail.get("eval_reason"),
                "rubric": guardrail.get("rubric"),
                "message_quality": message_quality,
            }

    # Determine initial state
    initial_state = (
        EngagementState.queued if action_enum != ActionType.ignore
        else EngagementState.detected
    )

    engagement = Engagement(
        signal_id=signal_id,
        org_id=org_id,
        assigned_to=user_id,
        action_type=action_enum,
        state=initial_state,
        content_generated=content_generated,
        guardrail_snapshot=guardrail_snapshot,
    )

    db.add(engagement)
    await db.flush()
    await db.refresh(engagement)

    logger.info(
        "Created engagement %s for signal %s: action=%s, state=%s, quality=%.1f",
        engagement.engagement_id,
        signal_id,
        action_type_str,
        initial_state.value,
        message_quality or 0.0,
    )

    return engagement


# ── Approve ─────────────────────────────────────────────────


async def approve_engagement(
    db: AsyncSession,
    engagement_id: UUID,
    org_id: UUID,
    user_id: UUID,
    content_final: str | None = None,
) -> Engagement:
    """Approve an engagement, optionally with edited content.

    Raises:
        ValueError: if engagement not found or not in 'queued' state.
    """
    engagement = await _get_engagement(db, engagement_id, org_id)
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")

    if engagement.state != EngagementState.queued:
        raise ValueError(
            f"Engagement must be in 'queued' state to approve, currently '{engagement.state.value}'"
        )

    engagement.state = EngagementState.approved
    engagement.approved_by = user_id
    engagement.approved_at = datetime.now(timezone.utc)
    engagement.content_final = content_final or engagement.content_generated

    await db.flush()
    await db.refresh(engagement)

    logger.info("Approved engagement %s by user %s", engagement_id, user_id)
    return engagement


# ── Reject ──────────────────────────────────────────────────


async def reject_engagement(
    db: AsyncSession,
    engagement_id: UUID,
    org_id: UUID,
    user_id: UUID,
    reason: str | None = None,
) -> Engagement:
    """Reject an engagement.

    Raises:
        ValueError: if engagement not found or not in 'queued' state.
    """
    engagement = await _get_engagement(db, engagement_id, org_id)
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")

    if engagement.state != EngagementState.queued:
        raise ValueError(
            f"Engagement must be in 'queued' state to reject, currently '{engagement.state.value}'"
        )

    engagement.state = EngagementState.rejected

    await db.flush()
    await db.refresh(engagement)

    logger.info(
        "Rejected engagement %s by user %s. Reason: %s",
        engagement_id,
        user_id,
        reason or "none",
    )
    return engagement


# ── Send ────────────────────────────────────────────────────


async def send_engagement(
    db: AsyncSession,
    engagement_id: UUID,
    org_id: UUID,
) -> Engagement:
    """Send an approved engagement.

    Foresignal keeps every outbound human-in-the-loop: on send we email the
    approving rep the final draft + source link so they can post it on the
    target platform (Reddit/HN/GitHub/LinkedIn). The state transitions to
    'sent' regardless of email delivery; delivery_status records the outcome.

    Raises:
        ValueError: if engagement not found or not in 'approved' state.
    """
    from sqlalchemy import select as _select

    from app.integrations.sendgrid import send_engagement_notification
    from app.models.signal_score import SignalScore
    from app.models.user import User

    engagement = await _get_engagement(db, engagement_id, org_id)
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")

    if engagement.state != EngagementState.approved:
        raise ValueError(
            f"Engagement must be in 'approved' state to send, currently '{engagement.state.value}'"
        )

    recipient_email: str | None = None
    if engagement.approved_by:
        approver = (
            await db.execute(_select(User).where(User.id == engagement.approved_by))
        ).scalars().first()
        if approver:
            recipient_email = approver.email

    composite = None
    if engagement.signal_id:
        score_row = (
            await db.execute(
                _select(SignalScore).where(SignalScore.signal_id == engagement.signal_id)
            )
        ).scalars().first()
        if score_row:
            composite = score_row.composite_score

    delivered_via_email = False
    if recipient_email and engagement.signal:
        delivered_via_email = await send_engagement_notification(
            recipient_email,
            platform=engagement.signal.platform.value,
            action_type=engagement.action_type.value,
            author_handle=engagement.signal.author_handle,
            source_url=engagement.signal.url,
            content=engagement.content_final or engagement.content_generated or "",
            signal_score=composite,
        )

    engagement.state = EngagementState.sent
    engagement.sent_at = datetime.now(timezone.utc)
    engagement.delivery_status = "email_sent" if delivered_via_email else "logged"

    logger.info(
        "Sent engagement %s (%s -> @%s on %s, email=%s)",
        engagement_id,
        engagement.action_type.value,
        engagement.signal.author_handle if engagement.signal else "unknown",
        engagement.signal.platform.value if engagement.signal else "unknown",
        delivered_via_email,
    )

    await db.flush()
    await db.refresh(engagement)

    return engagement


# ── Record Reply ────────────────────────────────────────────


async def record_reply(
    db: AsyncSession,
    engagement_id: UUID,
    org_id: UUID,
) -> Engagement:
    """Record that a reply was received on a sent engagement.

    Raises:
        ValueError: if engagement not found or not in 'sent' state.
    """
    engagement = await _get_engagement(db, engagement_id, org_id)
    if engagement is None:
        raise ValueError(f"Engagement {engagement_id} not found")

    if engagement.state != EngagementState.sent:
        raise ValueError(
            f"Engagement must be in 'sent' state to record reply, currently '{engagement.state.value}'"
        )

    engagement.reply_received = True
    engagement.reply_at = datetime.now(timezone.utc)
    engagement.state = EngagementState.awaiting_reply

    await db.flush()
    await db.refresh(engagement)

    logger.info("Recorded reply for engagement %s", engagement_id)
    return engagement


# ── Approval Queue ──────────────────────────────────────────


async def get_approval_queue(
    db: AsyncSession,
    org_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict], int]:
    """Get queued engagements for approval, ordered by signal score descending.

    Returns:
        Tuple of (list of engagement dicts with enriched signal data, total count).
    """
    # Count query
    count_query = (
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.state == EngagementState.queued,
            )
        )
    )
    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    # Main query with signal and score join
    offset = (page - 1) * page_size
    query = (
        select(Engagement)
        .options(selectinload(Engagement.signal))
        .outerjoin(SignalScore, Engagement.signal_id == SignalScore.signal_id)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.state == EngagementState.queued,
            )
        )
        .order_by(SignalScore.composite_score.desc().nullslast())
        .offset(offset)
        .limit(page_size)
    )

    result = await db.execute(query)
    engagements = result.scalars().unique().all()

    # Enrich with signal data
    enriched = []
    for eng in engagements:
        eng_dict = _engagement_to_dict(eng)

        # Get signal score
        score_result = await db.execute(
            select(SignalScore).where(SignalScore.signal_id == eng.signal_id)
        )
        score = score_result.scalars().first()
        eng_dict["signal_score"] = score.composite_score if score else None

        enriched.append(eng_dict)

    return enriched, total


# ── List Engagements ────────────────────────────────────────


async def get_engagements(
    db: AsyncSession,
    org_id: UUID,
    filters: EngagementListParams,
) -> tuple[list[dict], int]:
    """Get filtered and paginated engagements.

    Returns:
        Tuple of (list of engagement dicts with enriched signal data, total count).
    """
    # Build base conditions
    conditions = [Engagement.org_id == org_id]

    if filters.state:
        try:
            state_enum = EngagementState(filters.state)
            conditions.append(Engagement.state == state_enum)
        except ValueError:
            pass

    if filters.action_type:
        try:
            action_enum = ActionType(filters.action_type)
            conditions.append(Engagement.action_type == action_enum)
        except ValueError:
            pass

    # Count
    count_query = (
        select(func.count())
        .select_from(Engagement)
        .where(and_(*conditions))
    )
    count_result = await db.execute(count_query)
    total = count_result.scalar() or 0

    # Data
    offset = (filters.page - 1) * filters.page_size
    query = (
        select(Engagement)
        .options(selectinload(Engagement.signal))
        .where(and_(*conditions))
        .order_by(Engagement.created_at.desc())
        .offset(offset)
        .limit(filters.page_size)
    )

    result = await db.execute(query)
    engagements = result.scalars().unique().all()

    enriched = []
    for eng in engagements:
        eng_dict = _engagement_to_dict(eng)

        score_result = await db.execute(
            select(SignalScore).where(SignalScore.signal_id == eng.signal_id)
        )
        score = score_result.scalars().first()
        eng_dict["signal_score"] = score.composite_score if score else None

        enriched.append(eng_dict)

    return enriched, total


# ── Stats ───────────────────────────────────────────────────


async def get_engagement_stats(
    db: AsyncSession,
    org_id: UUID,
) -> dict:
    """Get engagement statistics for an organization."""
    # Total count
    total_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(Engagement.org_id == org_id)
    )
    total = total_result.scalar() or 0

    # By state
    state_result = await db.execute(
        select(Engagement.state, func.count())
        .where(Engagement.org_id == org_id)
        .group_by(Engagement.state)
    )
    by_state = {row[0].value: row[1] for row in state_result.all()}

    # By action type
    action_result = await db.execute(
        select(Engagement.action_type, func.count())
        .where(Engagement.org_id == org_id)
        .group_by(Engagement.action_type)
    )
    by_action_type = {row[0].value: row[1] for row in action_result.all()}

    # Sent today
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    sent_today_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.state == EngagementState.sent,
                Engagement.sent_at >= today_start,
            )
        )
    )
    sent_today = sent_today_result.scalar() or 0

    # Reply rate: replies / total sent
    sent_count = by_state.get("sent", 0) + by_state.get("awaiting_reply", 0) + by_state.get("done", 0)
    reply_count_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.reply_received == True,  # noqa: E712
            )
        )
    )
    reply_count = reply_count_result.scalar() or 0
    reply_rate = (reply_count / sent_count * 100) if sent_count > 0 else 0.0

    return {
        "total": total,
        "by_state": by_state,
        "by_action_type": by_action_type,
        "sent_today": sent_today,
        "reply_rate": round(reply_rate, 1),
    }


# ── Helpers ─────────────────────────────────────────────────


async def _get_engagement(
    db: AsyncSession, engagement_id: UUID, org_id: UUID
) -> Engagement | None:
    """Fetch an engagement by ID, scoped to org."""
    result = await db.execute(
        select(Engagement)
        .options(selectinload(Engagement.signal))
        .where(
            and_(
                Engagement.engagement_id == engagement_id,
                Engagement.org_id == org_id,
            )
        )
    )
    return result.scalars().first()


def _engagement_to_dict(eng: Engagement) -> dict:
    """Convert an Engagement ORM object to a response dict with signal enrichment."""
    return {
        "engagement_id": eng.engagement_id,
        "signal_id": eng.signal_id,
        "org_id": eng.org_id,
        "assigned_to": eng.assigned_to,
        "action_type": eng.action_type.value,
        "state": eng.state.value,
        "content_generated": eng.content_generated,
        "content_final": eng.content_final,
        "guardrail_snapshot": eng.guardrail_snapshot,
        "approved_by": eng.approved_by,
        "approved_at": eng.approved_at,
        "sent_at": eng.sent_at,
        "delivery_status": eng.delivery_status,
        "reply_received": eng.reply_received,
        "reply_at": eng.reply_at,
        "escalation_count": eng.escalation_count,
        "created_at": eng.created_at,
        "signal_content": eng.signal.content if eng.signal else None,
        "signal_platform": eng.signal.platform.value if eng.signal else None,
        "signal_author_handle": eng.signal.author_handle if eng.signal else None,
        "signal_url": eng.signal.url if eng.signal else None,
        "signal_score": None,  # Filled by caller
    }
