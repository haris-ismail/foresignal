"""Billing service: plan limits, usage tracking, and subscription management."""

import logging
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization, PlanType

logger = logging.getLogger(__name__)

# ── Plan Limits ─────────────────────────────────────────────

PLAN_LIMITS: dict[str, dict] = {
    "starter": {
        "signals_per_month": 500,
        "max_users": 2,
        "crm_write": False,
        "autonomous_dm": False,
        "analytics_full": False,
        "api_access": False,
    },
    "growth": {
        "signals_per_month": 5000,
        "max_users": 10,
        "crm_write": True,
        "autonomous_dm": False,
        "analytics_full": True,
        "api_access": False,
    },
    "pro": {
        "signals_per_month": -1,
        "max_users": -1,
        "crm_write": True,
        "autonomous_dm": True,
        "analytics_full": True,
        "api_access": True,
    },  # -1 = unlimited
}

PLAN_PRICES: dict[str, int] = {
    "starter": 99,
    "growth": 399,
    "pro": 999,
}

PLAN_ORDER: list[str] = ["starter", "growth", "pro"]


# ── Get Current Plan ────────────────────────────────────────


async def get_current_plan(db: AsyncSession, org_id: UUID) -> dict:
    """Return plan details + usage + limits for an organization."""
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalars().first()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    plan_name = org.plan.value if hasattr(org.plan, "value") else str(org.plan)
    limits = PLAN_LIMITS.get(plan_name, PLAN_LIMITS["starter"])
    price = PLAN_PRICES.get(plan_name, 99)

    signals_limit = limits["signals_per_month"]
    usage_pct = get_usage_percentage_sync(org.signal_count_month, signals_limit)

    return {
        "plan": plan_name,
        "plan_id": org.plan_id,
        "org_name": org.name,
        "org_id": str(org.id),
        "signal_count_month": org.signal_count_month,
        "price": price,
        "limits": limits,
        "usage_percentage": usage_pct,
    }


# ── Check Signal Limit ──────────────────────────────────────


async def check_signal_limit(db: AsyncSession, org_id: UUID) -> bool:
    """Return True if org is under its signal limit.

    Raises HTTPException 429 if the org has exceeded its monthly signal quota.
    """
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalars().first()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    plan_name = org.plan.value if hasattr(org.plan, "value") else str(org.plan)
    limits = PLAN_LIMITS.get(plan_name, PLAN_LIMITS["starter"])
    max_signals = limits["signals_per_month"]

    # -1 means unlimited
    if max_signals == -1:
        return True

    if org.signal_count_month >= max_signals:
        raise HTTPException(
            status_code=429,
            detail=f"Monthly signal limit of {max_signals} reached for {plan_name} plan. "
            f"Upgrade your plan to continue.",
        )

    return True


# ── Increment Signal Count ───────────────────────────────────


async def increment_signal_count(db: AsyncSession, org_id: UUID) -> int:
    """Thread-safe increment of signal_count_month. Returns the new count."""
    result = await db.execute(
        update(Organization)
        .where(Organization.id == org_id)
        .values(
            signal_count_month=Organization.signal_count_month + 1,
        )
        .returning(Organization.signal_count_month)
    )
    new_count = result.scalar_one()
    logger.info("Incremented signal count for org %s to %d", org_id, new_count)
    return new_count


# ── Reset Monthly Counts ─────────────────────────────────────


async def reset_monthly_counts(db: AsyncSession) -> int:
    """Reset signal_count_month to 0 for all organizations.

    Called by Celery beat on the 1st of each month.
    Returns the number of organizations reset.
    """
    result = await db.execute(
        update(Organization)
        .where(Organization.signal_count_month > 0)
        .values(signal_count_month=0)
    )
    count = result.rowcount
    logger.info("Reset monthly signal counts for %d organizations", count)
    return count


# ── Usage Percentage ─────────────────────────────────────────


async def get_usage_percentage(db: AsyncSession, org_id: UUID) -> float:
    """Return current_count / limit * 100. Returns 0.0 for unlimited plans."""
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalars().first()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    plan_name = org.plan.value if hasattr(org.plan, "value") else str(org.plan)
    limits = PLAN_LIMITS.get(plan_name, PLAN_LIMITS["starter"])
    max_signals = limits["signals_per_month"]

    return get_usage_percentage_sync(org.signal_count_month, max_signals)


def get_usage_percentage_sync(current_count: int, limit: int) -> float:
    """Pure computation of usage percentage."""
    if limit == -1:
        return 0.0
    if limit == 0:
        return 100.0
    return round((current_count / limit) * 100, 1)


# ── Upgrade Plan ─────────────────────────────────────────────


async def upgrade_plan(db: AsyncSession, org_id: UUID, new_plan: str) -> dict:
    """Upgrade an organization to a higher plan.

    Validates plan ordering (cannot downgrade).
    In production this would call the Pioneer billing API.
    """
    if new_plan not in PLAN_LIMITS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid plan: {new_plan}. Valid plans: {', '.join(PLAN_ORDER)}",
        )

    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalars().first()
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")

    current_plan = org.plan.value if hasattr(org.plan, "value") else str(org.plan)
    current_idx = PLAN_ORDER.index(current_plan) if current_plan in PLAN_ORDER else 0
    new_idx = PLAN_ORDER.index(new_plan)

    if new_idx <= current_idx:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot downgrade from {current_plan} to {new_plan}. "
            f"Contact support for plan changes.",
        )

    # Update plan
    await db.execute(
        update(Organization)
        .where(Organization.id == org_id)
        .values(plan=PlanType(new_plan))
    )

    logger.info("Upgraded org %s from %s to %s", org_id, current_plan, new_plan)

    return {
        "previous_plan": current_plan,
        "new_plan": new_plan,
        "price": PLAN_PRICES[new_plan],
        "limits": PLAN_LIMITS[new_plan],
    }
