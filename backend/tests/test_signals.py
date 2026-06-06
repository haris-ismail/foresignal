"""Signal endpoints: list, stats, ignore, cross-org isolation."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_signals_stats_returns_counts(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/signals/stats", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert "total" in body and body["total"] >= 0
    assert "by_platform" in body
    assert "by_status" in body


@pytest.mark.asyncio
async def test_signals_list_paginates(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/signals/?page=1&page_size=5", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["page"] == 1
    assert body["page_size"] == 5
    assert len(body["items"]) <= 5


@pytest.mark.asyncio
async def test_signal_search_substring(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/signals/?search=looking&page_size=3", headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 0
    for item in body["items"]:
        assert "looking" in item["content"].lower()


@pytest.mark.asyncio
async def test_signal_404_for_unknown_id(client: AsyncClient, auth_headers: dict):
    r = await client.get(f"/api/v1/signals/{uuid.uuid4()}", headers=auth_headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_cross_org_isolation(client: AsyncClient, auth_headers: dict):
    """A fresh user in a different org must not see the demo org's signals."""
    suffix = uuid.uuid4().hex[:8]
    email = f"iso-{suffix}@example.com"
    reg = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Isol12345!",
            "display_name": "Iso Tester",
            "company_name": f"Iso Co {suffix}",
            "tos_accepted": True, "privacy_accepted": True,
        },
    )
    assert reg.status_code == 201
    other_token = reg.json()["access_token"]
    other_headers = {"Authorization": f"Bearer {other_token}"}

    # New org has zero signals — even though the demo org has many.
    stats = await client.get("/api/v1/signals/stats", headers=other_headers)
    assert stats.status_code == 200
    assert stats.json()["total"] == 0

    # Direct ID lookup of a demo-org signal must 404 for the new user.
    demo_list = await client.get("/api/v1/signals/?page_size=1", headers=auth_headers)
    if demo_list.json()["items"]:
        demo_sid = demo_list.json()["items"][0]["signal_id"]
        leak = await client.get(f"/api/v1/signals/{demo_sid}", headers=other_headers)
        assert leak.status_code == 404
