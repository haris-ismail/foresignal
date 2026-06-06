"""Calendly webhook: signature validation, attribution, idempotency."""
from __future__ import annotations

import hashlib
import hmac
import json
import time
import uuid

import pytest
from httpx import AsyncClient

from app.core.config import settings


def _sign(body: bytes) -> tuple[str, str]:
    ts = str(int(time.time()))
    sig = hmac.new(
        settings.CALENDLY_WEBHOOK_SIGNING_KEY.encode(),
        f"{ts}.{body.decode()}".encode(),
        hashlib.sha256,
    ).hexdigest()
    return ts, sig


def _envelope(event: str, payload: dict, delivery_uuid: str | None = None) -> dict:
    env: dict = {"event": event, "payload": payload}
    if delivery_uuid:
        env["uuid"] = delivery_uuid
    return env


@pytest.mark.asyncio
async def test_webhook_rejects_missing_signature(client: AsyncClient):
    r = await client.post(
        "/api/v1/calendly/webhook",
        json=_envelope("invitee.created", {}),
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_webhook_rejects_bad_signature(client: AsyncClient):
    r = await client.post(
        "/api/v1/calendly/webhook",
        json=_envelope("invitee.created", {}),
        headers={"Calendly-Webhook-Signature": "t=1,v1=deadbeef"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_webhook_no_attribution_returns_200_with_status(client: AsyncClient):
    body = json.dumps(
        _envelope(
            "invitee.created",
            {"email": "stranger@example.com"},
            delivery_uuid=f"pytest-no-attr-{uuid.uuid4().hex[:8]}",
        )
    ).encode()
    ts, sig = _sign(body)
    r = await client.post(
        "/api/v1/calendly/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "Calendly-Webhook-Signature": f"t={ts},v1={sig}",
        },
    )
    assert r.status_code == 200
    assert r.json()["status"] == "no_attribution"


@pytest.mark.asyncio
async def test_webhook_idempotency_returns_duplicate(client: AsyncClient):
    """CP7 (B7.5): identical delivery_uuid → second call is `duplicate`."""
    delivery = f"pytest-idem-{uuid.uuid4().hex[:8]}"
    body = json.dumps(
        _envelope(
            "invitee.created",
            {"email": "stranger@example.com"},
            delivery_uuid=delivery,
        )
    ).encode()
    ts, sig = _sign(body)
    headers = {
        "Content-Type": "application/json",
        "Calendly-Webhook-Signature": f"t={ts},v1={sig}",
    }

    r1 = await client.post("/api/v1/calendly/webhook", content=body, headers=headers)
    r2 = await client.post("/api/v1/calendly/webhook", content=body, headers=headers)
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["status"] == "duplicate"
    assert r2.json()["delivery_id"] == delivery


@pytest.mark.asyncio
async def test_webhook_attribution_creates_outcome(client: AsyncClient, auth_headers: dict):
    """Successful booking with signal_id in tracking → outcome row created/updated."""
    # Find a real signal we own
    sig_resp = await client.get("/api/v1/signals/?page_size=1", headers=auth_headers)
    items = sig_resp.json()["items"]
    if not items:
        pytest.skip("no signals available")
    signal_id = items[0]["signal_id"]

    body = json.dumps(
        _envelope(
            "invitee.created",
            {
                "email": "stranger@example.com",
                "tracking": {"foresignal_signal_id": signal_id},
                "event": {"start_time": "2026-12-01T15:00:00Z"},
            },
            delivery_uuid=f"pytest-attr-{uuid.uuid4().hex[:8]}",
        )
    ).encode()
    ts, sig = _sign(body)
    r = await client.post(
        "/api/v1/calendly/webhook",
        content=body,
        headers={
            "Content-Type": "application/json",
            "Calendly-Webhook-Signature": f"t={ts},v1={sig}",
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["status"] == "ok"
    assert body["signal_id"] == signal_id
    assert body["action"] in ("created", "updated")
