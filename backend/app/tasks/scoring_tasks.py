"""Celery tasks for scoring signals through the agent pipeline."""

import asyncio
import logging
import uuid

from sqlalchemy import select

from app.agents.graph import run_agent_pipeline
from app.core.database import get_celery_session
from app.models.organization import Organization
from app.models.signal import Signal, SignalStatus
from app.models.signal_score import SignalScore
from app.services.scoring_service import score_signal
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async coroutine from synchronous Celery task context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(
    name="app.tasks.scoring_tasks.score_new_signals",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def score_new_signals(self, org_id: str):
    """Score all unscored (status='new') signals for an organization.

    Runs each signal through the full agent graph pipeline, then persists
    the resulting SignalScore and updates signal status to 'scored'.
    """
    logger.info("Starting scoring pipeline for org %s", org_id)

    async def _score():
        async with get_celery_session() as db:
            try:
                org_uuid = uuid.UUID(org_id)

                # Fetch the organization
                org_result = await db.execute(
                    select(Organization).where(Organization.id == org_uuid)
                )
                org = org_result.scalars().first()
                if org is None:
                    logger.error("Organization %s not found", org_id)
                    return 0

                icp_config = org.icp_config or {}
                scoring_config = org.scoring_config or {}

                # Query all unscored signals for this org
                signals_result = await db.execute(
                    select(Signal).where(
                        Signal.org_id == org_uuid,
                        Signal.status == SignalStatus.new,
                    ).order_by(Signal.created_at.asc())
                )
                signals = signals_result.scalars().all()

                if not signals:
                    logger.info("No new signals to score for org %s", org_id)
                    return 0

                logger.info(
                    "Found %d unscored signals for org %s", len(signals), org_id
                )

                scored_count = 0
                for signal in signals:
                    try:
                        # Run the full agent pipeline
                        pipeline_result = await run_agent_pipeline(
                            signal_id=str(signal.signal_id),
                            org_id=str(org.id),
                            signal_content=signal.content,
                            platform=signal.platform.value,
                            platform_metadata=signal.platform_metadata or {},
                            author_handle=signal.author_handle,
                            icp_config=icp_config,
                            scoring_config=scoring_config,
                        )

                        # Check for critical errors
                        errors = pipeline_result.get("errors", [])
                        if errors:
                            logger.warning(
                                "Pipeline had errors for signal %s: %s",
                                signal.signal_id,
                                errors,
                            )

                        # Persist score using the scoring service
                        await score_signal(
                            db=db,
                            signal=signal,
                            org=org,
                            llm_extraction=pipeline_result.get("llm_extraction"),
                            intent_class=pipeline_result.get("intent_class"),
                            buying_stage=pipeline_result.get("buying_stage"),
                            intent_probability=pipeline_result.get("intent_probability", 0.0),
                            urgency_weight=pipeline_result.get("urgency_weight", 0.2),
                            company_data=pipeline_result.get("company_data"),
                        )

                        # Update signal status to scored
                        signal.status = SignalStatus.scored

                        # Update signal with enriched data if available
                        if pipeline_result.get("company_data", {}).get("primary_company"):
                            signal.company = pipeline_result["company_data"]["primary_company"]
                        if pipeline_result.get("prospect_data", {}).get("primary_role"):
                            signal.author_role = pipeline_result["prospect_data"]["primary_role"]

                        scored_count += 1

                    except Exception:
                        logger.exception(
                            "Failed to score signal %s", signal.signal_id
                        )
                        # Continue with next signal rather than failing the entire batch
                        continue

                await db.commit()
                logger.info(
                    "Scored %d/%d signals for org %s",
                    scored_count,
                    len(signals),
                    org_id,
                )
                return scored_count

            except Exception:
                await db.rollback()
                raise

    try:
        return _run_async(_score())
    except Exception as exc:
        logger.exception("Scoring task failed for org %s", org_id)
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.tasks.scoring_tasks.score_single_signal",
    bind=True,
    max_retries=3,
    default_retry_delay=30,
)
def score_single_signal(self, signal_id: str, org_id: str):
    """Score a single signal by ID through the agent pipeline."""
    logger.info("Scoring single signal %s for org %s", signal_id, org_id)

    async def _score_one():
        async with get_celery_session() as db:
            try:
                signal_uuid = uuid.UUID(signal_id)
                org_uuid = uuid.UUID(org_id)

                # Fetch organization
                org_result = await db.execute(
                    select(Organization).where(Organization.id == org_uuid)
                )
                org = org_result.scalars().first()
                if org is None:
                    logger.error("Organization %s not found", org_id)
                    return None

                # Fetch signal
                signal_result = await db.execute(
                    select(Signal).where(
                        Signal.signal_id == signal_uuid,
                        Signal.org_id == org_uuid,
                    )
                )
                signal = signal_result.scalars().first()
                if signal is None:
                    logger.error("Signal %s not found for org %s", signal_id, org_id)
                    return None

                # Check if already scored - delete existing score for re-scoring
                existing_result = await db.execute(
                    select(SignalScore).where(SignalScore.signal_id == signal_uuid)
                )
                existing_score = existing_result.scalars().first()
                if existing_score:
                    await db.delete(existing_score)
                    await db.flush()

                icp_config = org.icp_config or {}
                scoring_config = org.scoring_config or {}

                # Run pipeline
                pipeline_result = await run_agent_pipeline(
                    signal_id=str(signal.signal_id),
                    org_id=str(org.id),
                    signal_content=signal.content,
                    platform=signal.platform.value,
                    platform_metadata=signal.platform_metadata or {},
                    author_handle=signal.author_handle,
                    icp_config=icp_config,
                    scoring_config=scoring_config,
                )

                # Persist score
                signal_score = await score_signal(
                    db=db,
                    signal=signal,
                    org=org,
                    llm_extraction=pipeline_result.get("llm_extraction"),
                    intent_class=pipeline_result.get("intent_class"),
                    buying_stage=pipeline_result.get("buying_stage"),
                    intent_probability=pipeline_result.get("intent_probability", 0.0),
                    urgency_weight=pipeline_result.get("urgency_weight", 0.2),
                    company_data=pipeline_result.get("company_data"),
                )

                # Update signal status
                signal.status = SignalStatus.scored
                if pipeline_result.get("company_data", {}).get("primary_company"):
                    signal.company = pipeline_result["company_data"]["primary_company"]
                if pipeline_result.get("prospect_data", {}).get("primary_role"):
                    signal.author_role = pipeline_result["prospect_data"]["primary_role"]

                await db.commit()

                return {
                    "score_id": str(signal_score.score_id),
                    "composite_score": signal_score.composite_score,
                    "signal_id": signal_id,
                }

            except Exception:
                await db.rollback()
                raise

    try:
        return _run_async(_score_one())
    except Exception as exc:
        logger.exception("Single signal scoring failed: %s", signal_id)
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.tasks.scoring_tasks.schedule_scoring_for_all_orgs",
)
def schedule_scoring_for_all_orgs():
    """Iterate all organizations and dispatch scoring tasks for each."""
    logger.info("Scheduling scoring for all organizations")

    async def _schedule():
        async with get_celery_session() as db:
            result = await db.execute(select(Organization))
            orgs = result.scalars().all()
            count = 0
            for org in orgs:
                # Only score orgs that have ICP config set up
                if org.icp_config:
                    score_new_signals.delay(str(org.id))
                    count += 1
            return count

    count = _run_async(_schedule())
    logger.info("Dispatched scoring for %d organizations", count)
    return count
