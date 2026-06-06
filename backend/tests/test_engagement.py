"""Engagement state machine + guardrail snapshot persistence."""
from __future__ import annotations

import pytest
from httpx import AsyncClient


async def _find_scored_signal_without_engagement(client: AsyncClient, headers: dict) -> str | None:
    """Use the analytics + engagement endpoints to find a scored signal that
    doesn't yet have an engagement. Returns None when none are available
    (in which case the dependent tests skip)."""
    sig_resp = await client.get(
        "/api/v1/signals/?status=scored&page_size=20", headers=headers
    )
    sig_resp.raise_for_status()
    eng_resp = await client.get("/api/v1/engagement/?page_size=100", headers=headers)
    eng_resp.raise_for_status()
    engaged_ids = {e["signal_id"] for e in eng_resp.json()["items"]}
    for s in sig_resp.json()["items"]:
        if s["signal_id"] not in engaged_ids:
            return s["signal_id"]
    return None


@pytest.mark.asyncio
async def test_engagement_state_machine_create_approve_send(
    client: AsyncClient, auth_headers: dict
):
    """End-to-end: queued → approved → sent. Verifies guardrail_snapshot is
    persisted (CP5/B6.4) and delivery_status reflects the email outcome."""
    sid = await _find_scored_signal_without_engagement(client, auth_headers)
    if sid is None:
        pytest.skip("no scored signal without an engagement available in this DB")

    create = await client.post(
        "/api/v1/engagement/", headers=auth_headers, json={"signal_id": sid}
    )
    assert create.status_code == 201, create.text
    e = create.json()
    assert e["state"] in ("queued", "detected")  # detected = "ignore" action
    eid = e["engagement_id"]

    if e["state"] != "queued":
        pytest.skip("scoring decided this signal isn't engageable; nothing to approve")

    # CP5: guardrail snapshot persisted
    assert e.get("guardrail_snapshot") is not None
    gs = e["guardrail_snapshot"]
    assert "passed" in gs and "rubric" in gs
    assert "personalization" in gs["rubric"]

    # Approve
    appr = await client.patch(
        f"/api/v1/engagement/{eid}/approve",
        headers=auth_headers, json={},
    )
    assert appr.status_code == 200
    assert appr.json()["state"] == "approved"
    assert appr.json()["approved_at"] is not None

    # Send
    sent = await client.post(f"/api/v1/engagement/{eid}/send", headers=auth_headers)
    assert sent.status_code == 200
    body = sent.json()
    assert body["state"] == "sent"
    # CP12: email provider must accept the message (Mailpit is always-on in dev)
    assert body["delivery_status"] in ("email_sent", "logged")

    # Re-approve must fail (state is now sent)
    bad = await client.patch(
        f"/api/v1/engagement/{eid}/approve", headers=auth_headers, json={}
    )
    assert bad.status_code == 400


@pytest.mark.asyncio
async def test_engagement_queue_ordered_by_score(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/engagement/queue?page_size=10", headers=auth_headers)
    assert r.status_code == 200
    items = r.json()["items"]
    scores = [i["signal_score"] for i in items if i["signal_score"] is not None]
    assert scores == sorted(scores, reverse=True)


@pytest.mark.asyncio
async def test_engagement_stats_shape(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/engagement/stats", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    for k in ("total", "by_state", "by_action_type", "sent_today", "reply_rate"):
        assert k in body
