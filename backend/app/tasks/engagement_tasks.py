"""Celery tasks for engagement lifecycle and billing resets."""

import asyncio
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, select

from app.core.database import get_celery_session
from app.models.engagement import Engagement, EngagementState
from app.models.organization import Organization
from app.models.revenue_outcome import RevenueOutcome, ClosedStatus
from app.services.billing_service import reset_monthly_counts
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async coroutine from synchronous Celery task context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


# ── Check Pending Replies ────────────────────────────────────


@celery_app.task(
    name="app.tasks.engagement_tasks.check_pending_replies",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def check_pending_replies(self, org_id: str | None = None) -> dict:
    """Check engagements in 'sent' state older than 72h and escalate if no reply.

    If org_id is provided, only checks that org. Otherwise checks all orgs.
    """
    logger.info("Checking pending replies for org=%s", org_id or "all")

    async def _check():
        async with get_celery_session() as db:
            try:
                cutoff = datetime.now(timezone.utc) - timedelta(hours=72)

                # Build conditions
                conditions = [
                    Engagement.state == EngagementState.sent,
                    Engagement.sent_at < cutoff,
                    Engagement.reply_received == False,  # noqa: E712
                ]

                if org_id:
                    from uuid import UUID
                    conditions.append(Engagement.org_id == UUID(org_id))

                # Find stale engagements
                result = await db.execute(
                    select(Engagement).where(and_(*conditions))
                )
                stale_engagements = result.scalars().all()

                escalated_count = 0
                for eng in stale_engagements:
                    eng.state = EngagementState.escalated
                    eng.escalation_count = eng.escalation_count + 1
                    db.add(eng)
                    escalated_count += 1

                    logger.info(
                        "Escalated engagement %s (sent at %s, no reply after 72h)",
                        eng.engagement_id,
                        eng.sent_at,
                    )

                await db.commit()

                logger.info(
                    "Escalated %d engagements with no reply after 72h",
                    escalated_count,
                )
                return {
                    "checked": len(stale_engagements),
                    "escalated": escalated_count,
                }

            except Exception:
                await db.rollback()
                raise

    try:
        return _run_async(_check())
    except Exception as exc:
        logger.exception("Failed to check pending replies")
        raise self.retry(exc=exc)


# ── Reset Monthly Signal Counts ──────────────────────────────


@celery_app.task(
    name="app.tasks.engagement_tasks.reset_monthly_signal_counts",
)
def reset_monthly_signal_counts() -> dict:
    """Reset signal_count_month to 0 for all organizations.

    Scheduled to run on the 1st of each month via Celery beat.
    """
    logger.info("Starting monthly signal count reset")

    async def _reset():
        async with get_celery_session() as db:
            try:
                count = await reset_monthly_counts(db)
                await db.commit()
                logger.info("Reset monthly signal counts for %d organizations", count)
                return {"reset_count": count}
            except Exception:
                await db.rollback()
                raise

    return _run_async(_reset())


# ── Schedule Check for All Orgs ──────────────────────────────


@celery_app.task(
    name="app.tasks.engagement_tasks.schedule_pending_reply_checks",
)
def schedule_pending_reply_checks() -> int:
    """Dispatch check_pending_replies for all organizations.

    Scheduled hourly via Celery beat.
    """
    logger.info("Scheduling pending reply checks for all organizations")

    async def _schedule():
        async with get_celery_session() as db:
            result = await db.execute(select(Organization))
            orgs = result.scalars().all()
            count = 0
            for org in orgs:
                check_pending_replies.delay(str(org.id))
                count += 1
            return count

    count = _run_async(_schedule())
    logger.info("Dispatched pending reply checks for %d organizations", count)
    return count


# ── Process Outcome Updates (Learning Agent) ─────────────────


@celery_app.task(
    name="app.tasks.engagement_tasks.process_outcome_updates",
    bind=True,
    max_retries=3,
    default_retry_delay=120,
)
def process_outcome_updates(self, org_id: str) -> dict:
    """Pull CRM updates, record new outcomes, and trigger the learning agent
    for each closed outcome so scoring weights are adjusted.

    This task iterates over all outcomes for the org that have a closed_status
    of 'won' or 'lost' and runs the learning agent to update scoring weights.
    """
    logger.info("Processing outcome updates for org=%s", org_id)

    async def _process():
        from app.agents.learning_agent import update_scoring_weights

        async with get_celery_session() as db:
            try:
                # Find all closed outcomes that may need learning updates
                result = await db.execute(
                    select(RevenueOutcome).where(
                        and_(
                            RevenueOutcome.org_id == org_id,
                            RevenueOutcome.closed_status.in_([
                                ClosedStatus.won,
                                ClosedStatus.lost,
                            ]),
                        )
                    )
                )
                outcomes = result.scalars().all()

                updated_count = 0
                errors = []
                for outcome in outcomes:
                    try:
                        result = await update_scoring_weights(
                            db, org_id, str(outcome.outcome_id)
                        )
                        if result.get("status") == "updated":
                            updated_count += 1
                    except Exception as e:
                        logger.warning(
                            "Failed to update weights for outcome %s: %s",
                            outcome.outcome_id,
                            str(e),
                        )
                        errors.append(str(outcome.outcome_id))

                logger.info(
                    "Processed %d outcomes for org %s (%d weight updates, %d errors)",
                    len(outcomes),
                    org_id,
                    updated_count,
                    len(errors),
                )
                return {
                    "total_outcomes": len(outcomes),
                    "updated": updated_count,
                    "errors": errors,
                }

            except Exception:
                await db.rollback()
                raise

    try:
        return _run_async(_process())
    except Exception as exc:
        logger.exception("Failed to process outcome updates for org %s", org_id)
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.tasks.engagement_tasks.schedule_outcome_processing",
)
def schedule_outcome_processing() -> int:
    """Dispatch process_outcome_updates for all organizations.

    Scheduled daily via Celery beat.
    """
    logger.info("Scheduling outcome processing for all organizations")

    async def _schedule():
        async with get_celery_session() as db:
            result = await db.execute(select(Organization))
            orgs = result.scalars().all()
            count = 0
            for org in orgs:
                process_outcome_updates.delay(str(org.id))
                count += 1
            return count

    count = _run_async(_schedule())
    logger.info("Dispatched outcome processing for %d organizations", count)
    return count
