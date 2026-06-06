"""Scoring API endpoints: trigger scoring, view score breakdowns, update config."""

import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.signal import Signal
from app.models.signal_score import SignalScore
from app.models.user import User
from app.services.scoring_service import get_score_for_signal, update_org_scoring_config
from app.tasks.scoring_tasks import score_single_signal

router = APIRouter(prefix="/scoring", tags=["Scoring"])


# ── Schemas ──────────────────────────────────────────────────────


class ScoreBreakdownResponse(BaseModel):
    score_id: uuid.UUID
    signal_id: uuid.UUID
    org_id: uuid.UUID
    icp_match_score: float
    authority_score: float
    intent_probability: float
    urgency_weight: float
    revenue_potential: float
    composite_score: float
    feature_snapshot: dict
    llm_extraction: dict
    model_version: str
    scored_at: str

    model_config = {"from_attributes": True}


class ScoreTriggeredResponse(BaseModel):
    detail: str
    signal_id: str
    task_id: str | None = None


class ScoringConfigUpdateRequest(BaseModel):
    weights: dict[str, float] | None = Field(
        default=None,
        description="Custom scoring weights: icp_match, authority, intent, urgency, revenue",
    )
    thresholds: dict[str, float] | None = Field(
        default=None,
        description="Custom thresholds for engagement decisions",
    )
    auto_score: bool | None = Field(
        default=None,
        description="Enable or disable automatic scoring on ingestion",
    )


class ScoringConfigResponse(BaseModel):
    scoring_config: dict[str, Any]
    org_id: uuid.UUID


# ── POST /signals/{signal_id}/score ── manually trigger scoring ──


@router.post(
    "/signals/{signal_id}/score",
    response_model=ScoreTriggeredResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def trigger_signal_scoring(
    signal_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScoreTriggeredResponse:
    """Manually trigger scoring for a specific signal.

    Dispatches a Celery task to run the full agent pipeline on the signal.
    The signal must belong to the user's organization.
    """
    # Verify signal exists and belongs to user's org
    result = await db.execute(
        select(Signal).where(
            Signal.signal_id == signal_id,
            Signal.org_id == current_user.org_id,
        )
    )
    signal = result.scalars().first()

    if signal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Signal not found",
        )

    # Dispatch scoring task
    task = score_single_signal.delay(
        str(signal_id),
        str(current_user.org_id),
    )

    return ScoreTriggeredResponse(
        detail="Scoring task dispatched",
        signal_id=str(signal_id),
        task_id=task.id if task else None,
    )


# ── GET /signals/{signal_id}/score ── get score breakdown ────────


@router.get(
    "/signals/{signal_id}/score",
    response_model=ScoreBreakdownResponse,
)
async def get_signal_score(
    signal_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ScoreBreakdownResponse:
    """Get the full score breakdown for a signal.

    Returns all component scores, the composite score, feature snapshot,
    and LLM extraction data.
    """
    signal_score = await get_score_for_signal(
        db=db,
        signal_id=signal_id,
        org_id=current_user.org_id,
    )

    if signal_score is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Score not found for this signal. Trigger scoring first.",
        )

    return ScoreBreakdownResponse(
        score_id=signal_score.score_id,
        signal_id=signal_score.signal_id,
        org_id=signal_score.org_id,
        icp_match_score=signal_score.icp_match_score,
        authority_score=signal_score.authority_score,
        intent_probability=signal_score.intent_probability,
        urgency_weight=signal_score.urgency_weight,
        revenue_potential=signal_score.revenue_potential,
        composite_score=signal_score.composite_score,
        feature_snapshot=signal_score.feature_snapshot,
        llm_extraction=signal_score.llm_extraction,
        model_version=signal_score.model_version,
        scored_at=signal_score.scored_at.isoformat(),
    )


# ── PATCH /org/scoring-config ── update org scoring weights ──────


@router.patch(
    "/org/scoring-config",
    response_model=ScoringConfigResponse,
)
async def update_scoring_config(
    config: ScoringConfigUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> ScoringConfigResponse:
    """Update the organization's scoring configuration.

    Only owners and admins can update scoring weights and thresholds.
    """
    update_data = {}

    if config.weights is not None:
        # Validate weight keys
        required_keys = {"icp_match", "authority", "intent", "urgency", "revenue"}
        provided_keys = set(config.weights.keys())
        if not required_keys.issubset(provided_keys):
            missing = required_keys - provided_keys
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Missing required weight keys: {missing}",
            )
        # Validate all values are non-negative
        for key, value in config.weights.items():
            if value < 0:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Weight '{key}' must be non-negative, got {value}",
                )
        update_data["weights"] = config.weights

    if config.thresholds is not None:
        update_data["thresholds"] = config.thresholds

    if config.auto_score is not None:
        update_data["auto_score"] = config.auto_score

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="No configuration fields provided to update",
        )

    try:
        org = await update_org_scoring_config(
            db=db,
            org_id=current_user.org_id,
            scoring_config=update_data,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        )

    return ScoringConfigResponse(
        scoring_config=org.scoring_config or {},
        org_id=org.id,
    )
