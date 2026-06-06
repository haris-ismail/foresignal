"""Billing API endpoints: plan info, subscription management, webhooks."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.user import User
from app.services.billing_service import (
    get_current_plan,
    upgrade_plan,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/billing", tags=["Billing"])


# ── Request / Response Schemas ───────────────────────────────


class PlanLimits(BaseModel):
    signals_per_month: int
    max_users: int
    crm_write: bool
    autonomous_dm: bool
    analytics_full: bool
    api_access: bool


class PlanInfoResponse(BaseModel):
    plan: str
    plan_id: str | None = None
    org_name: str
    org_id: str
    signal_count_month: int = 0
    price: int = 99
    limits: PlanLimits
    usage_percentage: float = 0.0


class UpgradeRequest(BaseModel):
    plan: str = Field(..., description="Target plan: growth or pro")


class UpgradeResponse(BaseModel):
    previous_plan: str
    new_plan: str
    price: int
    limits: PlanLimits


class InvoiceItem(BaseModel):
    id: str
    date: str
    amount: int
    status: str
    plan: str


# ── GET /plan ── Current plan with usage stats ───────────────


@router.get("/plan", response_model=PlanInfoResponse)
async def get_plan(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> PlanInfoResponse:
    """Return the current plan info, usage stats, and limits for the user's organization."""
    org = current_user.organization
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no associated organization",
        )

    plan_data = await get_current_plan(db, org.id)
    return PlanInfoResponse(**plan_data)


# ── POST /upgrade ── Upgrade to a higher plan ────────────────


@router.post("/upgrade", response_model=UpgradeResponse)
async def upgrade(
    request: UpgradeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> UpgradeResponse:
    """Upgrade the organization to a higher plan.

    In production, this would initiate a Pioneer/Stripe checkout session.
    For now it directly updates the org's plan.
    """
    org = current_user.organization
    if org is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no associated organization",
        )

    result = await upgrade_plan(db, org.id, request.plan)
    return UpgradeResponse(**result)


# ── POST /webhook ── Pioneer webhook handler (stub) ──────────


@router.post("/webhook", status_code=200)
async def webhook_handler(
    request: Request,
) -> dict:
    """Handle incoming webhook from billing provider (Pioneer/Stripe).

    Stub implementation - logs the payload for development.
    In production, this would:
    - Verify webhook signature
    - Handle subscription.created, subscription.updated, subscription.cancelled
    - Handle payment.succeeded, payment.failed
    - Update org plan and status accordingly
    """
    try:
        payload = await request.json()
    except Exception:
        payload = {}

    event_type = payload.get("type", "unknown")
    logger.info("Received billing webhook: type=%s, payload=%s", event_type, payload)

    return {"received": True, "event_type": event_type}


# ── GET /invoices ── Invoice history (stub) ──────────────────


@router.get("/invoices", response_model=list[InvoiceItem])
async def get_invoices(
    current_user: User = Depends(get_current_user),
) -> list[InvoiceItem]:
    """Return invoice history for the organization.

    Stub implementation - returns empty list.
    In production, this would query Pioneer/Stripe for invoice data.
    """
    return []
