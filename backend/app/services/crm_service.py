"""CRM service: sync signals, outcomes, and deal updates between Foresignal and CRMs."""

import logging
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.hubspot import HubSpotClient
from app.integrations.salesforce import SalesforceClient
from app.models.organization import Organization
from app.models.revenue_outcome import CRMPlatform, RevenueOutcome
from app.models.signal import Signal

logger = logging.getLogger(__name__)


# ── Helpers ──────────────────────────────────────────────────


def _get_crm_config(org: Organization) -> dict[str, Any]:
    """Safely extract crm_config from the organization."""
    return org.crm_config or {}


def _get_salesforce_client(crm_config: dict[str, Any]) -> SalesforceClient | None:
    """Build a SalesforceClient from org crm_config if available."""
    sf_config = crm_config.get("salesforce")
    if not sf_config or not sf_config.get("access_token") or not sf_config.get("instance_url"):
        return None
    return SalesforceClient(
        access_token=sf_config["access_token"],
        instance_url=sf_config["instance_url"],
    )


def _get_hubspot_client(crm_config: dict[str, Any]) -> HubSpotClient | None:
    """Build a HubSpotClient from org crm_config if available."""
    hs_config = crm_config.get("hubspot")
    if not hs_config or not hs_config.get("api_key"):
        return None
    return HubSpotClient(api_key=hs_config["api_key"])


async def _get_org(db: AsyncSession, org_id: UUID) -> Organization | None:
    """Fetch an organization by ID."""
    result = await db.execute(select(Organization).where(Organization.id == org_id))
    return result.scalars().first()


# ── Sync Signal to CRM ──────────────────────────────────────


async def sync_signal_to_crm(
    db: AsyncSession,
    signal_id: UUID,
    org_id: UUID,
    crm_platform: str,
) -> dict[str, Any]:
    """Sync a signal to the specified CRM as a lead/contact.

    Fetches the signal, gets org CRM config, creates a lead/contact in the CRM,
    and stores the crm_contact_id on the matching revenue outcome (if any).
    """
    # Fetch signal
    result = await db.execute(
        select(Signal).where(Signal.signal_id == signal_id, Signal.org_id == org_id)
    )
    signal = result.scalars().first()
    if not signal:
        logger.error("Signal %s not found for org %s", signal_id, org_id)
        return {"success": False, "error": "Signal not found"}

    # Fetch org
    org = await _get_org(db, org_id)
    if not org:
        return {"success": False, "error": "Organization not found"}

    crm_config = _get_crm_config(org)

    # Build signal and prospect data dicts
    signal_data: dict[str, Any] = {
        "platform": signal.platform.value if hasattr(signal.platform, "value") else str(signal.platform),
        "content": signal.content,
        "url": signal.url,
        "score": None,
        "created_at": signal.created_at.isoformat() if signal.created_at else None,
    }

    prospect_data: dict[str, Any] = {
        "author_handle": signal.author_handle,
        "company": signal.company or "Unknown",
        "last_name": signal.author_handle,
    }

    crm_contact_id: str | None = None

    if crm_platform == "salesforce":
        client = _get_salesforce_client(crm_config)
        if not client:
            return {"success": False, "error": "Salesforce not configured"}
        try:
            result_data = await client.create_lead(signal_data, prospect_data)
            crm_contact_id = result_data.get("id")
        finally:
            await client.close()
    elif crm_platform == "hubspot":
        client_hs = _get_hubspot_client(crm_config)
        if not client_hs:
            return {"success": False, "error": "HubSpot not configured"}
        try:
            result_data = await client_hs.create_contact(signal_data, prospect_data)
            crm_contact_id = result_data.get("id")
        finally:
            await client_hs.close()
    else:
        return {"success": False, "error": f"Unsupported CRM platform: {crm_platform}"}

    if not crm_contact_id:
        return {
            "success": False,
            "error": result_data.get("error", "Failed to create CRM contact"),
        }

    # Update any existing revenue outcomes for this signal with the CRM contact ID
    crm_enum = CRMPlatform.salesforce if crm_platform == "salesforce" else CRMPlatform.hubspot
    await db.execute(
        update(RevenueOutcome)
        .where(
            RevenueOutcome.signal_id == signal_id,
            RevenueOutcome.org_id == org_id,
        )
        .values(
            crm_contact_id=crm_contact_id,
            crm_platform=crm_enum,
        )
    )

    logger.info(
        "Synced signal %s to %s (contact_id: %s)",
        signal_id,
        crm_platform,
        crm_contact_id,
    )

    return {
        "success": True,
        "crm_contact_id": crm_contact_id,
        "crm_platform": crm_platform,
    }


# ── Sync Outcome to CRM ─────────────────────────────────────


async def sync_outcome_to_crm(
    db: AsyncSession,
    outcome_id: UUID,
) -> dict[str, Any]:
    """Sync a revenue outcome to the configured CRM as an opportunity/deal.

    Fetches the outcome, creates an opportunity/deal in the CRM, and updates
    the outcome record with the crm_opportunity_id.
    """
    # Fetch outcome
    result = await db.execute(
        select(RevenueOutcome).where(RevenueOutcome.outcome_id == outcome_id)
    )
    outcome = result.scalars().first()
    if not outcome:
        return {"success": False, "error": "Outcome not found"}

    # Fetch org
    org = await _get_org(db, outcome.org_id)
    if not org:
        return {"success": False, "error": "Organization not found"}

    crm_config = _get_crm_config(org)

    # Determine which CRM platform to use
    crm_platform = outcome.crm_platform.value if outcome.crm_platform else None

    # If no platform set on outcome, use whichever is configured
    if not crm_platform:
        if crm_config.get("salesforce", {}).get("access_token"):
            crm_platform = "salesforce"
        elif crm_config.get("hubspot", {}).get("api_key"):
            crm_platform = "hubspot"
        else:
            return {"success": False, "error": "No CRM configured"}

    outcome_data: dict[str, Any] = {
        "signal_id": str(outcome.signal_id),
        "name": f"Foresignal Opportunity - {outcome.signal_id}",
        "opportunity_value": outcome.opportunity_value,
        "closed_status": outcome.closed_status.value if outcome.closed_status else "open",
        "close_date": outcome.close_date.isoformat() if outcome.close_date else None,
    }

    crm_opportunity_id: str | None = None

    if crm_platform == "salesforce":
        client = _get_salesforce_client(crm_config)
        if not client:
            return {"success": False, "error": "Salesforce not configured"}
        try:
            result_data = await client.create_opportunity(outcome_data)
            crm_opportunity_id = result_data.get("id")
        finally:
            await client.close()
    elif crm_platform == "hubspot":
        client_hs = _get_hubspot_client(crm_config)
        if not client_hs:
            return {"success": False, "error": "HubSpot not configured"}
        try:
            result_data = await client_hs.create_deal(outcome_data)
            crm_opportunity_id = result_data.get("id")
        finally:
            await client_hs.close()
    else:
        return {"success": False, "error": f"Unsupported CRM platform: {crm_platform}"}

    if not crm_opportunity_id:
        return {
            "success": False,
            "error": result_data.get("error", "Failed to create CRM opportunity"),
        }

    # Update outcome with CRM IDs
    crm_enum = CRMPlatform.salesforce if crm_platform == "salesforce" else CRMPlatform.hubspot
    await db.execute(
        update(RevenueOutcome)
        .where(RevenueOutcome.outcome_id == outcome_id)
        .values(
            crm_opportunity_id=crm_opportunity_id,
            crm_platform=crm_enum,
        )
    )

    logger.info(
        "Synced outcome %s to %s (opportunity_id: %s)",
        outcome_id,
        crm_platform,
        crm_opportunity_id,
    )

    return {
        "success": True,
        "crm_opportunity_id": crm_opportunity_id,
        "crm_platform": crm_platform,
    }


# ── Pull Outcome Updates from CRM ───────────────────────────


async def pull_outcome_updates(
    db: AsyncSession,
    org_id: UUID,
) -> list[dict[str, Any]]:
    """Pull deal/opportunity updates from CRM and update matching revenue outcomes.

    Returns list of updated outcomes.
    """
    org = await _get_org(db, org_id)
    if not org:
        return []

    crm_config = _get_crm_config(org)
    updated_outcomes: list[dict[str, Any]] = []

    # Determine last sync time (default to 24 hours ago)
    last_sync = crm_config.get("last_sync_at")
    if not last_sync:
        since = datetime.now(timezone.utc).replace(
            hour=0, minute=0, second=0, microsecond=0
        ).isoformat()
    else:
        since = last_sync

    # Pull from Salesforce
    sf_client = _get_salesforce_client(crm_config)
    if sf_client:
        try:
            sf_updates = await sf_client.get_opportunity_updates(since)
            for sf_update in sf_updates:
                opp_id = sf_update.get("crm_opportunity_id")
                if not opp_id:
                    continue

                # Find matching outcome
                result = await db.execute(
                    select(RevenueOutcome).where(
                        RevenueOutcome.crm_opportunity_id == opp_id,
                        RevenueOutcome.org_id == org_id,
                    )
                )
                outcome = result.scalars().first()
                if not outcome:
                    continue

                # Update outcome fields
                update_values: dict[str, Any] = {}
                if sf_update.get("amount") is not None:
                    update_values["opportunity_value"] = sf_update["amount"]
                if sf_update.get("stage"):
                    update_values["closed_status"] = _map_sf_stage_to_status(
                        sf_update["stage"]
                    )

                if update_values:
                    await db.execute(
                        update(RevenueOutcome)
                        .where(RevenueOutcome.outcome_id == outcome.outcome_id)
                        .values(**update_values)
                    )
                    updated_outcomes.append({
                        "outcome_id": str(outcome.outcome_id),
                        "crm_opportunity_id": opp_id,
                        "updates": update_values,
                        "platform": "salesforce",
                    })
        finally:
            await sf_client.close()

    # Pull from HubSpot
    hs_client = _get_hubspot_client(crm_config)
    if hs_client:
        try:
            hs_updates = await hs_client.get_deal_updates(since)
            for hs_update in hs_updates:
                deal_id = hs_update.get("crm_opportunity_id")
                if not deal_id:
                    continue

                result = await db.execute(
                    select(RevenueOutcome).where(
                        RevenueOutcome.crm_opportunity_id == deal_id,
                        RevenueOutcome.org_id == org_id,
                    )
                )
                outcome = result.scalars().first()
                if not outcome:
                    continue

                update_values = {}
                if hs_update.get("amount") is not None:
                    update_values["opportunity_value"] = float(hs_update["amount"])
                if hs_update.get("stage"):
                    update_values["closed_status"] = _map_hs_stage_to_status(
                        hs_update["stage"]
                    )

                if update_values:
                    await db.execute(
                        update(RevenueOutcome)
                        .where(RevenueOutcome.outcome_id == outcome.outcome_id)
                        .values(**update_values)
                    )
                    updated_outcomes.append({
                        "outcome_id": str(outcome.outcome_id),
                        "crm_opportunity_id": deal_id,
                        "updates": update_values,
                        "platform": "hubspot",
                    })
        finally:
            await hs_client.close()

    # Update last sync timestamp on org config
    now_iso = datetime.now(timezone.utc).isoformat()
    new_config = dict(crm_config)
    new_config["last_sync_at"] = now_iso
    await db.execute(
        update(Organization)
        .where(Organization.id == org_id)
        .values(crm_config=new_config)
    )

    logger.info(
        "Pulled %d CRM updates for org %s", len(updated_outcomes), org_id
    )

    return updated_outcomes


# ── CRM Status ──────────────────────────────────────────────


async def get_crm_status(
    db: AsyncSession,
    org_id: UUID,
) -> dict[str, Any]:
    """Return connection status for each CRM + last sync time."""
    org = await _get_org(db, org_id)
    if not org:
        return {"salesforce": {"connected": False}, "hubspot": {"connected": False}}

    crm_config = _get_crm_config(org)

    sf_config = crm_config.get("salesforce", {})
    hs_config = crm_config.get("hubspot", {})

    return {
        "salesforce": {
            "connected": bool(sf_config.get("access_token")),
            "instance_url": sf_config.get("instance_url"),
            "connected_at": sf_config.get("connected_at"),
        },
        "hubspot": {
            "connected": bool(hs_config.get("api_key")),
            "connected_at": hs_config.get("connected_at"),
        },
        "last_sync_at": crm_config.get("last_sync_at"),
    }


# ── Stage Mapping Helpers ────────────────────────────────────


def _map_sf_stage_to_status(stage: str) -> str:
    """Map Salesforce stage name to internal closed_status."""
    stage_lower = stage.lower()
    if "closed won" in stage_lower:
        return "won"
    if "closed lost" in stage_lower:
        return "lost"
    return "open"


def _map_hs_stage_to_status(stage: str) -> str:
    """Map HubSpot deal stage ID to internal closed_status."""
    stage_lower = stage.lower()
    if "closedwon" in stage_lower or "closed won" in stage_lower:
        return "won"
    if "closedlost" in stage_lower or "closed lost" in stage_lower:
        return "lost"
    return "open"
