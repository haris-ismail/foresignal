"""Calendly webhook receiver.

Calendly sends webhook events when a prospect books or cancels a meeting.
Signature header: `Calendly-Webhook-Signature: t=<unix_ts>,v1=<hex>`. We
validate with the shared signing key, then map invitee events back to the
originating signal/engagement and create / update a RevenueOutcome.

How attribution works:
  - When generating a scheduling link we embed `foresignal_signal_id` and
    `foresignal_engagement_id` in Calendly's `tracking` UTM params.
  - Calendly echoes those params back on the invitee event under
    `payload.tracking.utm_*` or `payload.tracking.salesforce_uuid`. We also
    fall back to scanning `payload.questions_and_answers` for an attribution
    string and to matching the invitee email against an engagement's
    approver.
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import async_session_factory
from app.integrations.calendly_client import webhook_signature_valid
from app.models.engagement import Engagement
from app.models.revenue_outcome import RevenueOutcome
from app.models.signal import Signal
from app.models.webhook_delivery import WebhookDelivery
from app.services.analytics_service import create_revenue_outcome

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/calendly", tags=["Calendly"])


def _parse_event_time(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except Exception:
        return None


def _try_uuid(value: Any) -> UUID | None:
    if not value:
        return None
    try:
        return UUID(str(value))
    except Exception:
        return None


def _extract_attribution(payload: dict[str, Any]) -> tuple[UUID | None, UUID | None]:
    """Pull signal_id + engagement_id out of any of the places Calendly may carry them.

    Order of preference:
      1. tracking dict explicitly populated by `create_single_use_link()`
      2. UTM-style fields on tracking (utm_content / utm_source convention)
      3. questions_and_answers containing 'foresignal_signal_id' / 'foresignal_engagement_id'
    """
    tracking = (payload.get("tracking") or {}) if isinstance(payload, dict) else {}
    signal_id = _try_uuid(tracking.get("foresignal_signal_id"))
    engagement_id = _try_uuid(tracking.get("foresignal_engagement_id"))
    if not signal_id:
        signal_id = _try_uuid(tracking.get("utm_content"))
    if not engagement_id:
        engagement_id = _try_uuid(tracking.get("utm_term"))

    if not signal_id or not engagement_id:
        for qa in payload.get("questions_and_answers") or []:
            q = (qa.get("question") or "").lower()
            a = qa.get("answer") or ""
            if "signal" in q and not signal_id:
                signal_id = _try_uuid(a)
            if "engagement" in q and not engagement_id:
                engagement_id = _try_uuid(a)

    return signal_id, engagement_id


async def _resolve_engagement_by_email(
    db: AsyncSession, invitee_email: str | None
) -> Engagement | None:
    """Fall back to matching invitee email against the rep that approved the engagement.

    This is the weakest attribution but useful when no tracking params survived.
    """
    if not invitee_email:
        return None
    from app.models.user import User

    user = (
        await db.execute(select(User).where(User.email == invitee_email))
    ).scalars().first()
    if not user:
        return None
    return (
        await db.execute(
            select(Engagement)
            .where(Engagement.approved_by == user.id)
            .order_by(Engagement.approved_at.desc())
            .limit(1)
        )
    ).scalars().first()


async def _handle_invitee_created(db: AsyncSession, payload: dict[str, Any]) -> dict:
    signal_id, engagement_id = _extract_attribution(payload)
    invitee_email = payload.get("email")
    meeting_at = _parse_event_time((payload.get("event") or {}).get("start_time")) or _parse_event_time(payload.get("scheduled_event", {}).get("start_time"))

    # Fall back to email-based engagement match
    if not engagement_id:
        eng = await _resolve_engagement_by_email(db, invitee_email)
        if eng:
            engagement_id = eng.engagement_id
            signal_id = signal_id or eng.signal_id

    if not signal_id:
        logger.warning(
            "Calendly invitee.created: no signal attribution (email=%s)",
            invitee_email,
        )
        return {"status": "no_attribution"}

    signal = (
        await db.execute(select(Signal).where(Signal.signal_id == signal_id))
    ).scalars().first()
    if not signal:
        logger.warning("Calendly: signal %s not found", signal_id)
        return {"status": "signal_not_found"}

    # Scope existence check by (signal_id, engagement_id) so multiple
    # engagements on the same signal can each have their own outcome row.
    # Fall back to signal-only lookup when engagement isn't known.
    if engagement_id:
        existing = (
            await db.execute(
                select(RevenueOutcome).where(
                    RevenueOutcome.signal_id == signal_id,
                    RevenueOutcome.engagement_id == engagement_id,
                    RevenueOutcome.org_id == signal.org_id,
                )
            )
        ).scalars().first()
    else:
        existing = (
            await db.execute(
                select(RevenueOutcome).where(
                    RevenueOutcome.signal_id == signal_id,
                    RevenueOutcome.org_id == signal.org_id,
                    RevenueOutcome.engagement_id.is_(None),
                )
            )
        ).scalars().first()

    if existing:
        existing.meeting_scheduled = True
        if meeting_at:
            existing.meeting_at = meeting_at
        if engagement_id and not existing.engagement_id:
            existing.engagement_id = engagement_id
        await db.flush()
        outcome_id = str(existing.outcome_id)
        action = "updated"
    else:
        outcome = await create_revenue_outcome(
            db=db,
            org_id=signal.org_id,
            signal_id=signal_id,
            engagement_id=engagement_id,
            meeting_scheduled=True,
            meeting_at=meeting_at,
        )
        outcome_id = str(outcome.outcome_id)
        action = "created"

    logger.info(
        "Calendly: %s revenue outcome %s for signal %s (engagement %s, meeting_at %s)",
        action, outcome_id, signal_id, engagement_id, meeting_at,
    )
    return {
        "status": "ok",
        "action": action,
        "outcome_id": outcome_id,
        "signal_id": str(signal_id),
        "engagement_id": str(engagement_id) if engagement_id else None,
    }


async def _handle_invitee_canceled(db: AsyncSession, payload: dict[str, Any]) -> dict:
    signal_id, _ = _extract_attribution(payload)
    if not signal_id:
        invitee_email = payload.get("email")
        eng = await _resolve_engagement_by_email(db, invitee_email)
        if eng:
            signal_id = eng.signal_id
    if not signal_id:
        return {"status": "no_attribution"}

    outcome = (
        await db.execute(
            select(RevenueOutcome).where(RevenueOutcome.signal_id == signal_id)
        )
    ).scalars().first()
    if not outcome:
        return {"status": "no_outcome"}

    outcome.meeting_scheduled = False
    outcome.meeting_at = None
    await db.flush()
    return {"status": "ok", "outcome_id": str(outcome.outcome_id)}


@router.post("/webhook", status_code=200)
async def calendly_webhook(
    request: Request,
    calendly_webhook_signature: str | None = Header(default=None),
) -> dict:
    """Receive a Calendly v2 webhook event.

    Returns 200 even when attribution fails — Calendly retries on non-2xx, and
    we don't want to thrash the queue when the issue is a missing tracking
    param. The body of the response indicates what happened.
    """
    body = await request.body()

    if not calendly_webhook_signature or not webhook_signature_valid(
        payload=body, signature_header=calendly_webhook_signature
    ):
        logger.warning("Calendly webhook rejected: bad/missing signature")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid Calendly signature",
        )

    import json
    try:
        event = json.loads(body.decode())
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON body",
        )

    event_type = event.get("event") or ""
    payload = event.get("payload") or {}

    # Calendly v2 includes a per-delivery id in the envelope (`uuid`) or, for
    # invitee events, in payload.uri. Use whichever is available, fall back to
    # a hash of the body so retries we can't otherwise identify still dedupe.
    delivery_id = (
        event.get("uuid")
        or (payload.get("uri") if isinstance(payload, dict) else None)
        or hashlib.sha256(body).hexdigest()
    )

    async with async_session_factory() as db:
        # Idempotency: insert the delivery row first. ON CONFLICT means a
        # replay returns "duplicate" without re-processing.
        try:
            db.add(WebhookDelivery(
                provider="calendly",
                delivery_id=str(delivery_id),
                event_type=event_type,
            ))
            await db.flush()
        except IntegrityError:
            await db.rollback()
            logger.info("Calendly webhook %s replay; skipping", delivery_id)
            return {"event": event_type, "status": "duplicate", "delivery_id": str(delivery_id)}

        try:
            if event_type == "invitee.created":
                result = await _handle_invitee_created(db, payload)
            elif event_type == "invitee.canceled":
                result = await _handle_invitee_canceled(db, payload)
            else:
                result = {"status": "ignored", "event": event_type}
            await db.commit()
            return {"event": event_type, "delivery_id": str(delivery_id), **result}
        except Exception:
            await db.rollback()
            logger.exception("Calendly webhook processing failed")
            return {"event": event_type, "status": "error"}
