"""Analytics API endpoints: dashboard KPIs, funnel, breakdowns, and revenue outcomes."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.analytics import (
    DashboardMetricsResponse,
    FunnelStageResponse,
    ModelPerformanceResponse,
    OutcomeCreateRequest,
    OutcomeResponse,
    PlatformBreakdownResponse,
    RevenueByTypeResponse,
    ScoreDistributionResponse,
)
from app.services.analytics_service import (
    create_revenue_outcome,
    get_dashboard_metrics,
    get_outcomes,
    get_platform_breakdown,
    get_revenue_by_signal_type,
    get_score_distribution,
    get_signal_funnel,
)

router = APIRouter(prefix="/analytics", tags=["Analytics"])


# ── GET /dashboard ── KPI metrics ────────────────────────────


@router.get("/dashboard", response_model=DashboardMetricsResponse)
async def dashboard_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DashboardMetricsResponse:
    """Return top-level KPI metrics for the dashboard."""
    metrics = await get_dashboard_metrics(db, current_user.org_id)
    return DashboardMetricsResponse(**metrics)


# ── GET /funnel ── signal-to-revenue funnel ──────────────────


@router.get("/funnel", response_model=list[FunnelStageResponse])
async def signal_funnel(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[FunnelStageResponse]:
    """Return signal-to-revenue funnel with conversion rates."""
    funnel = await get_signal_funnel(db, current_user.org_id, days)
    return [FunnelStageResponse(**stage) for stage in funnel]


# ── GET /platforms ── platform breakdown ─────────────────────


@router.get("/platforms", response_model=list[PlatformBreakdownResponse])
async def platform_breakdown(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[PlatformBreakdownResponse]:
    """Return signals, engagements, meetings, revenue by platform."""
    breakdown = await get_platform_breakdown(db, current_user.org_id, days)
    return [PlatformBreakdownResponse(**item) for item in breakdown]


# ── GET /score-distribution ── score histogram ───────────────


@router.get("/score-distribution", response_model=list[ScoreDistributionResponse])
async def score_distribution(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ScoreDistributionResponse]:
    """Return histogram of composite scores in 10-point buckets."""
    distribution = await get_score_distribution(db, current_user.org_id)
    return [ScoreDistributionResponse(**item) for item in distribution]


# ── GET /revenue-by-type ── revenue by intent class ──────────


@router.get("/revenue-by-type", response_model=list[RevenueByTypeResponse])
async def revenue_by_type(
    days: int = Query(default=30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RevenueByTypeResponse]:
    """Return revenue grouped by signal intent class."""
    breakdown = await get_revenue_by_signal_type(db, current_user.org_id, days)
    return [RevenueByTypeResponse(**item) for item in breakdown]


# ── GET /model-performance ── learning agent metrics ─────────


@router.get("/model-performance", response_model=ModelPerformanceResponse)
async def model_performance(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ModelPerformanceResponse:
    """Return model performance metrics for the learning agent feedback loop."""
    from app.agents.learning_agent import calculate_model_performance

    metrics = await calculate_model_performance(db, str(current_user.org_id))
    return ModelPerformanceResponse(**metrics)


# ── POST /outcomes ── record a revenue outcome ───────────────


@router.post(
    "/outcomes",
    response_model=OutcomeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_outcome(
    data: OutcomeCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OutcomeResponse:
    """Record a revenue outcome for a signal."""
    try:
        outcome = await create_revenue_outcome(
            db=db,
            org_id=current_user.org_id,
            signal_id=data.signal_id,
            engagement_id=data.engagement_id,
            meeting_scheduled=data.meeting_scheduled,
            meeting_at=data.meeting_at,
            opportunity_value=data.opportunity_value,
            closed_status=data.closed_status,
            crm_platform=data.crm_platform,
        )
        return OutcomeResponse.model_validate(outcome)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── GET /outcomes ── list revenue outcomes ───────────────────


@router.get("/outcomes", response_model=dict)
async def list_outcomes(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    """Return paginated list of revenue outcomes."""
    outcomes, total = await get_outcomes(
        db, current_user.org_id, page, page_size
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return {
        "items": [OutcomeResponse.model_validate(o) for o in outcomes],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }
