"""CRM integration API endpoints: connect/disconnect CRMs, sync, and status."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user, get_db, require_role
from app.models.organization import Organization
from app.models.user import User
from app.services.crm_service import (
    get_crm_status,
    pull_outcome_updates,
    sync_outcome_to_crm,
    sync_signal_to_crm,
)

router = APIRouter(prefix="/crm", tags=["CRM"])


# ── Request Schemas ──────────────────────────────────────────


class SalesforceConnectRequest(BaseModel):
    access_token: str = Field(..., min_length=1, description="Salesforce OAuth access token")
    instance_url: str = Field(..., min_length=1, description="Salesforce instance URL")


class HubSpotConnectRequest(BaseModel):
    api_key: str = Field(..., min_length=1, description="HubSpot private app API key")


class CRMSyncRequest(BaseModel):
    signal_id: str | None = Field(default=None, description="Specific signal to sync")
    outcome_id: str | None = Field(default=None, description="Specific outcome to sync")
    crm_platform: str | None = Field(default=None, description="Target CRM (salesforce or hubspot)")


# ── Response Schemas ─────────────────────────────────────────


class CRMConnectionStatus(BaseModel):
    connected: bool = False
    instance_url: str | None = None
    connected_at: str | None = None


class CRMStatusResponse(BaseModel):
    salesforce: CRMConnectionStatus = CRMConnectionStatus()
    hubspot: CRMConnectionStatus = CRMConnectionStatus()
    last_sync_at: str | None = None


class CRMSyncResponse(BaseModel):
    success: bool
    message: str
    details: dict | None = None


# ── POST /salesforce/connect ── Connect Salesforce ───────────


@router.post("/salesforce/connect", response_model=CRMSyncResponse)
async def connect_salesforce(
    request: SalesforceConnectRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> CRMSyncResponse:
    """Store Salesforce tokens in org.crm_config. Admin/owner only."""
    org = current_user.organization
    if not org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no associated organization",
        )

    crm_config: dict = dict(org.crm_config or {})
    crm_config["salesforce"] = {
        "access_token": request.access_token,
        "instance_url": request.instance_url,
        "connected_at": datetime.now(timezone.utc).isoformat(),
    }

    await db.execute(
        update(Organization)
        .where(Organization.id == org.id)
        .values(crm_config=crm_config)
    )

    return CRMSyncResponse(
        success=True,
        message="Salesforce connected successfully",
    )


# ── POST /hubspot/connect ── Connect HubSpot ────────────────


@router.post("/hubspot/connect", response_model=CRMSyncResponse)
async def connect_hubspot(
    request: HubSpotConnectRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> CRMSyncResponse:
    """Store HubSpot API key in org.crm_config. Admin/owner only."""
    org = current_user.organization
    if not org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no associated organization",
        )

    crm_config: dict = dict(org.crm_config or {})
    crm_config["hubspot"] = {
        "api_key": request.api_key,
        "connected_at": datetime.now(timezone.utc).isoformat(),
    }

    await db.execute(
        update(Organization)
        .where(Organization.id == org.id)
        .values(crm_config=crm_config)
    )

    return CRMSyncResponse(
        success=True,
        message="HubSpot connected successfully",
    )


# ── GET /status ── Connection status for all CRMs ───────────


@router.get("/status", response_model=CRMStatusResponse)
async def crm_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CRMStatusResponse:
    """Return connection status for all configured CRMs."""
    status_data = await get_crm_status(db, current_user.org_id)

    sf_data = status_data.get("salesforce", {})
    hs_data = status_data.get("hubspot", {})

    return CRMStatusResponse(
        salesforce=CRMConnectionStatus(
            connected=sf_data.get("connected", False),
            instance_url=sf_data.get("instance_url"),
            connected_at=sf_data.get("connected_at"),
        ),
        hubspot=CRMConnectionStatus(
            connected=hs_data.get("connected", False),
            connected_at=hs_data.get("connected_at"),
        ),
        last_sync_at=status_data.get("last_sync_at"),
    )


# ── POST /sync ── Manually trigger CRM sync ─────────────────


@router.post("/sync", response_model=CRMSyncResponse)
async def trigger_crm_sync(
    request: CRMSyncRequest = CRMSyncRequest(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CRMSyncResponse:
    """Manually trigger a CRM sync for the organization.

    Can sync a specific signal or outcome, or pull updates from CRM.
    """
    from uuid import UUID

    results: dict = {}

    # Sync specific signal
    if request.signal_id and request.crm_platform:
        signal_result = await sync_signal_to_crm(
            db=db,
            signal_id=UUID(request.signal_id),
            org_id=current_user.org_id,
            crm_platform=request.crm_platform,
        )
        results["signal_sync"] = signal_result

    # Sync specific outcome
    if request.outcome_id:
        outcome_result = await sync_outcome_to_crm(
            db=db,
            outcome_id=UUID(request.outcome_id),
        )
        results["outcome_sync"] = outcome_result

    # Pull updates from CRM (default action if no specific sync requested)
    if not request.signal_id and not request.outcome_id:
        updates = await pull_outcome_updates(db=db, org_id=current_user.org_id)
        results["pull_updates"] = {
            "updated_count": len(updates),
            "updates": updates,
        }

    success = all(
        r.get("success", True) if isinstance(r, dict) else True
        for r in results.values()
    )

    return CRMSyncResponse(
        success=success,
        message="CRM sync completed" if success else "CRM sync completed with errors",
        details=results,
    )


# ── POST /salesforce/disconnect ── Remove Salesforce config ──


@router.post("/salesforce/disconnect", response_model=CRMSyncResponse)
async def disconnect_salesforce(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> CRMSyncResponse:
    """Remove Salesforce configuration from org. Admin/owner only."""
    org = current_user.organization
    if not org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no associated organization",
        )

    crm_config: dict = dict(org.crm_config or {})
    crm_config.pop("salesforce", None)

    await db.execute(
        update(Organization)
        .where(Organization.id == org.id)
        .values(crm_config=crm_config)
    )

    return CRMSyncResponse(
        success=True,
        message="Salesforce disconnected successfully",
    )


# ── POST /hubspot/disconnect ── Remove HubSpot config ───────


@router.post("/hubspot/disconnect", response_model=CRMSyncResponse)
async def disconnect_hubspot(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role("owner", "admin")),
) -> CRMSyncResponse:
    """Remove HubSpot configuration from org. Admin/owner only."""
    org = current_user.organization
    if not org:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User has no associated organization",
        )

    crm_config: dict = dict(org.crm_config or {})
    crm_config.pop("hubspot", None)

    await db.execute(
        update(Organization)
        .where(Organization.id == org.id)
        .values(crm_config=crm_config)
    )

    return CRMSyncResponse(
        success=True,
        message="HubSpot disconnected successfully",
    )
