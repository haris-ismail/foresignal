from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.intelligence import (
    HeatmapResponse,
    IntelligenceOverviewResponse,
    SignalReceiptsResponse,
)
from app.services.intelligence_service import (
    get_market_overview,
    get_score_heatmap,
    list_signal_receipts,
)

router = APIRouter(prefix="/intelligence", tags=["Intelligence"])


@router.get("/overview", response_model=IntelligenceOverviewResponse)
async def intelligence_overview(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return await get_market_overview(db, current_user.org_id)


@router.get("/receipts", response_model=SignalReceiptsResponse)
async def signal_receipts(
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return {"items": await list_signal_receipts(db, current_user.org_id, limit)}


@router.get("/heatmap", response_model=HeatmapResponse)
async def score_heatmap(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    return {"items": await get_score_heatmap(db, current_user.org_id)}
