"""Engagement API endpoints: approval queue, lifecycle management, statistics."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.engagement import (
    EngagementApproveRequest,
    EngagementCreateRequest,
    EngagementListParams,
    EngagementRejectRequest,
    EngagementResponse,
    EngagementStatsResponse,
)
from app.services.engagement_service import (
    approve_engagement,
    create_engagement,
    get_approval_queue,
    get_engagement_stats,
    get_engagements,
    record_reply,
    reject_engagement,
    send_engagement,
)

router = APIRouter(prefix="/engagement", tags=["Engagement"])


# ── GET /stats ── engagement statistics ─────────────────────


@router.get("/stats", response_model=EngagementStatsResponse)
async def engagement_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EngagementStatsResponse:
    stats = await get_engagement_stats(db, current_user.org_id)
    return EngagementStatsResponse(**stats)


# ── GET /queue ── approval queue ────────────────────────────


@router.get("/queue", response_model=dict)
async def list_approval_queue(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    items, total = await get_approval_queue(
        db, current_user.org_id, page, page_size
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return {
        "items": [EngagementResponse(**item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


# ── GET / ── list all engagements ───────────────────────────


@router.get("/", response_model=dict)
async def list_engagements(
    state: str | None = Query(default=None),
    action_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict:
    filters = EngagementListParams(
        state=state,
        action_type=action_type,
        page=page,
        page_size=page_size,
    )

    items, total = await get_engagements(db, current_user.org_id, filters)
    total_pages = (total + page_size - 1) // page_size if total > 0 else 1

    return {
        "items": [EngagementResponse(**item) for item in items],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


# ── POST / ── create engagement from signal ─────────────────


@router.post("/", response_model=EngagementResponse, status_code=status.HTTP_201_CREATED)
async def create_new_engagement(
    request: EngagementCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EngagementResponse:
    try:
        engagement = await create_engagement(
            db=db,
            signal_id=request.signal_id,
            org_id=current_user.org_id,
            user_id=current_user.id,
        )
        return EngagementResponse.model_validate(engagement)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── PATCH /{engagement_id}/approve ── approve engagement ────


@router.patch("/{engagement_id}/approve", response_model=EngagementResponse)
async def approve(
    engagement_id: uuid.UUID,
    request: EngagementApproveRequest = EngagementApproveRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EngagementResponse:
    try:
        engagement = await approve_engagement(
            db=db,
            engagement_id=engagement_id,
            org_id=current_user.org_id,
            user_id=current_user.id,
            content_final=request.content_final,
        )
        return EngagementResponse.model_validate(engagement)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── PATCH /{engagement_id}/reject ── reject engagement ──────


@router.patch("/{engagement_id}/reject", response_model=EngagementResponse)
async def reject(
    engagement_id: uuid.UUID,
    request: EngagementRejectRequest = EngagementRejectRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EngagementResponse:
    try:
        engagement = await reject_engagement(
            db=db,
            engagement_id=engagement_id,
            org_id=current_user.org_id,
            user_id=current_user.id,
            reason=request.reason,
        )
        return EngagementResponse.model_validate(engagement)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── POST /{engagement_id}/send ── send approved engagement ──


@router.post("/{engagement_id}/send", response_model=EngagementResponse)
async def send(
    engagement_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EngagementResponse:
    try:
        engagement = await send_engagement(
            db=db,
            engagement_id=engagement_id,
            org_id=current_user.org_id,
        )
        return EngagementResponse.model_validate(engagement)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )


# ── PATCH /{engagement_id}/reply ── record reply ────────────


@router.patch("/{engagement_id}/reply", response_model=EngagementResponse)
async def reply(
    engagement_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> EngagementResponse:
    try:
        engagement = await record_reply(
            db=db,
            engagement_id=engagement_id,
            org_id=current_user.org_id,
        )
        return EngagementResponse.model_validate(engagement)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        )
