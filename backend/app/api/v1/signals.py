import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.signal import SignalStatus
from app.models.user import User
from app.schemas.signal import (
    ManualIngestRequest,
    SignalDetailResponse,
    SignalListParams,
    SignalResponse,
    SignalStatsResponse,
)
from app.services.signal_service import (
    get_signal_by_id,
    get_signal_stats,
    get_signals,
    update_signal_status,
)
from app.tasks.ingestion_tasks import run_signal_ingestion

router = APIRouter(prefix="/signals", tags=["Signals"])


# ── GET /stats ── signal statistics ──────────────────────────
@router.get("/stats", response_model=SignalStatsResponse)
async def signal_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SignalStatsResponse:
    stats = await get_signal_stats(db, current_user.org_id)
    return SignalStatsResponse(**stats)


# ── GET / ── list signals with filters ───────────────────────
@router.get("/", response_model=dict)
async def list_signals(
    platform: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    intent_class: str | None = Query(default=None),
    min_score: float | None = Query(default=None),
    max_score: float | None = Query(default=None),
    date_from: datetime | None = Query(default=None),
    date_to: datetime | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    filters = SignalListParams(
        platform=platform,
        status=status_filter,
        intent_class=intent_class,
        min_score=min_score,
        max_score=max_score,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        page_size=page_size,
    )

    signals, total_count = await get_signals(db, current_user.org_id, filters)
    total_pages = (total_count + page_size - 1) // page_size if total_count > 0 else 1

    return {
        "items": [SignalResponse.model_validate(s) for s in signals],
        "total": total_count,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


# ── GET /{signal_id} ── signal detail ────────────────────────
@router.get("/{signal_id}", response_model=SignalDetailResponse)
async def get_signal_detail(
    signal_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SignalDetailResponse:
    signal = await get_signal_by_id(db, current_user.org_id, signal_id)
    if signal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Signal not found",
        )

    # Build detail response; score and engagements will be None/empty if not yet
    # populated (those come from Module 4 - Scoring)
    response_data = SignalResponse.model_validate(signal).model_dump()
    response_data["score"] = None
    response_data["engagements"] = []

    return SignalDetailResponse(**response_data)


# ── POST /ingest ── manually trigger ingestion (admin only) ──
@router.post("/ingest", status_code=status.HTTP_202_ACCEPTED)
async def trigger_ingestion(
    data: ManualIngestRequest,
    current_user: User = Depends(require_role("owner", "admin")),
) -> dict:
    run_signal_ingestion.delay(
        str(current_user.org_id),
        subreddits=data.subreddits,
        keywords=data.keywords,
        hn_feeds=data.hn_feeds,
        github_repos=data.github_repos,
        sources=data.sources,
        limit=data.limit,
    )
    return {
        "detail": "Ingestion task dispatched",
        "sources": data.sources or "default (hackernews, github, reddit if creds)",
        "subreddits": data.subreddits,
        "keywords": data.keywords,
        "hn_feeds": data.hn_feeds,
        "github_repos": data.github_repos,
        "limit": data.limit,
    }


# ── PATCH /{signal_id}/ignore ── mark signal as ignored ──────
@router.patch("/{signal_id}/ignore", response_model=SignalResponse)
async def ignore_signal(
    signal_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SignalResponse:
    signal = await update_signal_status(
        db, signal_id, current_user.org_id, SignalStatus.ignored
    )
    if signal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Signal not found",
        )
    return SignalResponse.model_validate(signal)
