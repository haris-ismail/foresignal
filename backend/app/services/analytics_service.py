"""Analytics service: dashboard metrics, funnel, breakdowns, and revenue analysis."""

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from sqlalchemy import and_, case, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.engagement import Engagement, EngagementState
from app.models.revenue_outcome import ClosedStatus, RevenueOutcome
from app.models.signal import Signal
from app.models.signal_score import SignalScore

logger = logging.getLogger(__name__)


# ── Dashboard KPI Metrics ────────────────────────────────────


async def get_dashboard_metrics(db: AsyncSession, org_id: UUID) -> dict:
    """Return top-level KPI metrics for the dashboard."""
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=7)

    # Signals today
    signals_today_result = await db.execute(
        select(func.count())
        .select_from(Signal)
        .where(
            and_(
                Signal.org_id == org_id,
                Signal.created_at >= today_start,
            )
        )
    )
    total_signals_today = signals_today_result.scalar() or 0

    # Signals this week
    signals_week_result = await db.execute(
        select(func.count())
        .select_from(Signal)
        .where(
            and_(
                Signal.org_id == org_id,
                Signal.created_at >= week_start,
            )
        )
    )
    total_signals_week = signals_week_result.scalar() or 0

    # High-score signals (composite_score >= 75)
    high_score_result = await db.execute(
        select(func.count())
        .select_from(SignalScore)
        .where(
            and_(
                SignalScore.org_id == org_id,
                SignalScore.composite_score >= 75.0,
            )
        )
    )
    high_score_signals_count = high_score_result.scalar() or 0

    # Pending approvals (engagements in 'queued' state)
    pending_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.state == EngagementState.queued,
            )
        )
    )
    pending_approvals_count = pending_result.scalar() or 0

    # Engagements sent this week
    sent_week_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.state.in_([
                    EngagementState.sent,
                    EngagementState.awaiting_reply,
                    EngagementState.done,
                ]),
                Engagement.sent_at >= week_start,
            )
        )
    )
    engagement_sent_week = sent_week_result.scalar() or 0

    # Reply rate: replied / sent (all time)
    total_sent_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.state.in_([
                    EngagementState.sent,
                    EngagementState.awaiting_reply,
                    EngagementState.done,
                ]),
            )
        )
    )
    total_sent = total_sent_result.scalar() or 0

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
    reply_rate = (reply_count / total_sent * 100) if total_sent > 0 else 0.0

    # Meeting rate: outcomes with meeting_scheduled / total engagements sent
    meetings_result = await db.execute(
        select(func.count())
        .select_from(RevenueOutcome)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.meeting_scheduled == True,  # noqa: E712
            )
        )
    )
    meeting_count = meetings_result.scalar() or 0
    meeting_rate = (meeting_count / total_sent * 100) if total_sent > 0 else 0.0

    # Pipeline influenced: sum of open opportunity_value
    pipeline_result = await db.execute(
        select(func.coalesce(func.sum(RevenueOutcome.opportunity_value), 0))
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.closed_status == ClosedStatus.open,
            )
        )
    )
    pipeline_influenced = pipeline_result.scalar() or Decimal("0.00")

    # Revenue attributed: sum of won revenue_amount
    revenue_result = await db.execute(
        select(func.coalesce(func.sum(RevenueOutcome.revenue_amount), 0))
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.closed_status == ClosedStatus.won,
            )
        )
    )
    revenue_attributed = revenue_result.scalar() or Decimal("0.00")

    return {
        "total_signals_today": total_signals_today,
        "total_signals_week": total_signals_week,
        "high_score_signals_count": high_score_signals_count,
        "pending_approvals_count": pending_approvals_count,
        "engagement_sent_week": engagement_sent_week,
        "reply_rate": round(reply_rate, 2),
        "meeting_rate": round(meeting_rate, 2),
        "pipeline_influenced": pipeline_influenced,
        "revenue_attributed": revenue_attributed,
    }


# ── Signal-to-Revenue Funnel ────────────────────────────────


async def get_signal_funnel(
    db: AsyncSession, org_id: UUID, days: int = 30
) -> list[dict]:
    """Return funnel stages from signals detected to revenue, with conversion rates."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Stage 1: Signals detected
    signals_detected_result = await db.execute(
        select(func.count())
        .select_from(Signal)
        .where(and_(Signal.org_id == org_id, Signal.created_at >= cutoff))
    )
    signals_detected = signals_detected_result.scalar() or 0

    # Stage 2: Scored (signals that have a score)
    scored_result = await db.execute(
        select(func.count())
        .select_from(SignalScore)
        .join(Signal, SignalScore.signal_id == Signal.signal_id)
        .where(and_(Signal.org_id == org_id, Signal.created_at >= cutoff))
    )
    scored = scored_result.scalar() or 0

    # Stage 3: Engaged (engagements created)
    engaged_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(and_(Engagement.org_id == org_id, Engagement.created_at >= cutoff))
    )
    engaged = engaged_result.scalar() or 0

    # Stage 4: Replied
    replied_result = await db.execute(
        select(func.count())
        .select_from(Engagement)
        .where(
            and_(
                Engagement.org_id == org_id,
                Engagement.created_at >= cutoff,
                Engagement.reply_received == True,  # noqa: E712
            )
        )
    )
    replied = replied_result.scalar() or 0

    # Stage 5: Meetings
    meetings_result = await db.execute(
        select(func.count())
        .select_from(RevenueOutcome)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.recorded_at >= cutoff,
                RevenueOutcome.meeting_scheduled == True,  # noqa: E712
            )
        )
    )
    meetings = meetings_result.scalar() or 0

    # Stage 6: Opportunities
    opportunities_result = await db.execute(
        select(func.count())
        .select_from(RevenueOutcome)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.recorded_at >= cutoff,
                RevenueOutcome.opportunity_created == True,  # noqa: E712
            )
        )
    )
    opportunities = opportunities_result.scalar() or 0

    # Stage 7: Revenue (won deals)
    revenue_result = await db.execute(
        select(func.count())
        .select_from(RevenueOutcome)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.recorded_at >= cutoff,
                RevenueOutcome.closed_status == ClosedStatus.won,
            )
        )
    )
    revenue = revenue_result.scalar() or 0

    stages = [
        ("Signals Detected", signals_detected),
        ("Scored", scored),
        ("Engaged", engaged),
        ("Replied", replied),
        ("Meetings", meetings),
        ("Opportunities", opportunities),
        ("Revenue", revenue),
    ]

    funnel: list[dict] = []
    for i, (stage_name, count) in enumerate(stages):
        if i == 0:
            conversion_rate = 100.0
        else:
            prev_count = stages[i - 1][1]
            conversion_rate = (count / prev_count * 100) if prev_count > 0 else 0.0
            # Counts at later stages can exceed the prior stage when attribution
            # crosses the funnel window (e.g. Calendly bookings for signals whose
            # engagements were created before `days` ago). Clamp so the rate
            # stays meaningful as "% reached this stage" instead of >100%.
            conversion_rate = min(conversion_rate, 100.0)

        funnel.append({
            "stage": stage_name,
            "count": count,
            "conversion_rate": round(conversion_rate, 2),
        })

    return funnel


# ── Platform Breakdown ───────────────────────────────────────


async def get_platform_breakdown(
    db: AsyncSession, org_id: UUID, days: int = 30
) -> list[dict]:
    """Return signals, engagements, meetings, revenue grouped by platform."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Signals by platform
    signal_result = await db.execute(
        select(Signal.platform, func.count())
        .where(and_(Signal.org_id == org_id, Signal.created_at >= cutoff))
        .group_by(Signal.platform)
    )
    signal_by_platform: dict[str, int] = {}
    for row in signal_result.all():
        platform_val = row[0].value if hasattr(row[0], "value") else str(row[0])
        signal_by_platform[platform_val] = row[1]

    # Engagements by platform (via signal join)
    engagement_result = await db.execute(
        select(Signal.platform, func.count())
        .select_from(Engagement)
        .join(Signal, Engagement.signal_id == Signal.signal_id)
        .where(and_(Engagement.org_id == org_id, Engagement.created_at >= cutoff))
        .group_by(Signal.platform)
    )
    engagement_by_platform: dict[str, int] = {}
    for row in engagement_result.all():
        platform_val = row[0].value if hasattr(row[0], "value") else str(row[0])
        engagement_by_platform[platform_val] = row[1]

    # Meetings by platform (via signal join)
    meeting_result = await db.execute(
        select(Signal.platform, func.count())
        .select_from(RevenueOutcome)
        .join(Signal, RevenueOutcome.signal_id == Signal.signal_id)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.recorded_at >= cutoff,
                RevenueOutcome.meeting_scheduled == True,  # noqa: E712
            )
        )
        .group_by(Signal.platform)
    )
    meeting_by_platform: dict[str, int] = {}
    for row in meeting_result.all():
        platform_val = row[0].value if hasattr(row[0], "value") else str(row[0])
        meeting_by_platform[platform_val] = row[1]

    # Revenue by platform
    revenue_result = await db.execute(
        select(
            Signal.platform,
            func.coalesce(func.sum(RevenueOutcome.revenue_amount), 0),
        )
        .select_from(RevenueOutcome)
        .join(Signal, RevenueOutcome.signal_id == Signal.signal_id)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.recorded_at >= cutoff,
                RevenueOutcome.closed_status == ClosedStatus.won,
            )
        )
        .group_by(Signal.platform)
    )
    revenue_by_platform: dict[str, float] = {}
    for row in revenue_result.all():
        platform_val = row[0].value if hasattr(row[0], "value") else str(row[0])
        revenue_by_platform[platform_val] = float(row[1])

    # Combine all platforms
    all_platforms = set(
        list(signal_by_platform.keys())
        + list(engagement_by_platform.keys())
        + list(meeting_by_platform.keys())
        + list(revenue_by_platform.keys())
    )

    breakdown: list[dict] = []
    for platform in sorted(all_platforms):
        breakdown.append({
            "platform": platform,
            "signals": signal_by_platform.get(platform, 0),
            "engagements": engagement_by_platform.get(platform, 0),
            "meetings": meeting_by_platform.get(platform, 0),
            "revenue": revenue_by_platform.get(platform, 0.0),
        })

    return breakdown


# ── Score Distribution ───────────────────────────────────────


async def get_score_distribution(
    db: AsyncSession, org_id: UUID
) -> list[dict]:
    """Return histogram of composite scores in 10-point buckets."""
    # Build bucket expression
    bucket_expr = case(
        (and_(SignalScore.composite_score >= 0, SignalScore.composite_score < 10), "0-10"),
        (and_(SignalScore.composite_score >= 10, SignalScore.composite_score < 20), "10-20"),
        (and_(SignalScore.composite_score >= 20, SignalScore.composite_score < 30), "20-30"),
        (and_(SignalScore.composite_score >= 30, SignalScore.composite_score < 40), "30-40"),
        (and_(SignalScore.composite_score >= 40, SignalScore.composite_score < 50), "40-50"),
        (and_(SignalScore.composite_score >= 50, SignalScore.composite_score < 60), "50-60"),
        (and_(SignalScore.composite_score >= 60, SignalScore.composite_score < 70), "60-70"),
        (and_(SignalScore.composite_score >= 70, SignalScore.composite_score < 80), "70-80"),
        (and_(SignalScore.composite_score >= 80, SignalScore.composite_score < 90), "80-90"),
        (SignalScore.composite_score >= 90, "90-100"),
        else_="unknown",
    ).label("bucket")

    result = await db.execute(
        select(bucket_expr, func.count().label("count"))
        .where(SignalScore.org_id == org_id)
        .group_by(bucket_expr)
        .order_by(bucket_expr)
    )

    rows = result.all()
    bucket_map = {row[0]: row[1] for row in rows}

    # Ensure all buckets present
    all_buckets = [
        "0-10", "10-20", "20-30", "30-40", "40-50",
        "50-60", "60-70", "70-80", "80-90", "90-100",
    ]

    return [
        {"bucket": b, "count": bucket_map.get(b, 0)}
        for b in all_buckets
    ]


# ── Revenue by Signal Type ───────────────────────────────────


async def get_revenue_by_signal_type(
    db: AsyncSession, org_id: UUID, days: int = 30
) -> list[dict]:
    """Return revenue grouped by intent_class from llm_extraction."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    # Join revenue_outcomes -> signals -> signal_scores to get intent_class
    # intent_class is stored in SignalScore.llm_extraction JSONB
    intent_class_expr = SignalScore.llm_extraction["intent_class"].astext.label(
        "intent_class"
    )

    result = await db.execute(
        select(
            intent_class_expr,
            func.count(RevenueOutcome.outcome_id).label("signal_count"),
            func.coalesce(func.sum(RevenueOutcome.revenue_amount), 0).label(
                "total_revenue"
            ),
        )
        .select_from(RevenueOutcome)
        .join(Signal, RevenueOutcome.signal_id == Signal.signal_id)
        .join(SignalScore, Signal.signal_id == SignalScore.signal_id)
        .where(
            and_(
                RevenueOutcome.org_id == org_id,
                RevenueOutcome.recorded_at >= cutoff,
            )
        )
        .group_by(intent_class_expr)
        .order_by(text("total_revenue DESC"))
    )

    rows = result.all()
    breakdown: list[dict] = []

    for row in rows:
        intent = row[0] or "unknown"
        count = row[1]
        revenue = float(row[2])
        avg_deal = revenue / count if count > 0 else 0.0

        breakdown.append({
            "intent_class": intent,
            "signals": count,
            "revenue": revenue,
            "avg_deal_size": round(avg_deal, 2),
        })

    return breakdown


# ── Create Outcome ───────────────────────────────────────────


async def create_revenue_outcome(
    db: AsyncSession,
    org_id: UUID,
    signal_id: UUID,
    engagement_id: UUID | None = None,
    meeting_scheduled: bool = False,
    meeting_at: datetime | None = None,
    opportunity_value: Decimal | None = None,
    closed_status: str | None = None,
    crm_platform: str | None = None,
) -> RevenueOutcome:
    """Create a new revenue outcome record."""
    from app.models.revenue_outcome import CRMPlatform, ClosedStatus as CS

    closed_enum = None
    if closed_status:
        try:
            closed_enum = CS(closed_status)
        except ValueError:
            pass

    crm_enum = None
    if crm_platform:
        try:
            crm_enum = CRMPlatform(crm_platform)
        except ValueError:
            pass

    opportunity_created = opportunity_value is not None and opportunity_value > 0
    revenue_amount = opportunity_value if closed_enum == CS.won else None

    outcome = RevenueOutcome(
        signal_id=signal_id,
        org_id=org_id,
        engagement_id=engagement_id,
        meeting_scheduled=meeting_scheduled,
        meeting_at=meeting_at,
        opportunity_created=opportunity_created,
        opportunity_value=opportunity_value,
        closed_status=closed_enum,
        revenue_amount=revenue_amount,
        crm_platform=crm_enum,
    )

    db.add(outcome)
    await db.flush()
    await db.refresh(outcome)

    logger.info(
        "Created revenue outcome %s for signal %s (org %s)",
        outcome.outcome_id,
        signal_id,
        org_id,
    )

    return outcome


# ── List Outcomes ────────────────────────────────────────────


async def get_outcomes(
    db: AsyncSession,
    org_id: UUID,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[RevenueOutcome], int]:
    """Return paginated revenue outcomes for an org."""
    count_result = await db.execute(
        select(func.count())
        .select_from(RevenueOutcome)
        .where(RevenueOutcome.org_id == org_id)
    )
    total = count_result.scalar() or 0

    offset = (page - 1) * page_size
    result = await db.execute(
        select(RevenueOutcome)
        .where(RevenueOutcome.org_id == org_id)
        .order_by(RevenueOutcome.recorded_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    outcomes = list(result.scalars().all())

    return outcomes, total
