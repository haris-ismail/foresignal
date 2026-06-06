"""Playbooks CRUD (CP13 / B9.4) + simulate endpoint."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_playbooks_list_seeds_defaults(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/playbooks/", headers=auth_headers)
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) >= 3
    names = {i["name"] for i in items}
    assert "Competitor Hijack" in names
    assert "Counter-Signal Suppression" in names
    assert "Pre-Visit Hot Account" in names


@pytest.mark.asyncio
async def test_playbook_create_patch_delete(client: AsyncClient, auth_headers: dict):
    name = f"pytest-playbook-{uuid.uuid4().hex[:6]}"
    create = await client.post(
        "/api/v1/playbooks/",
        headers=auth_headers,
        json={
            "name": name,
            "description": "created by pytest",
            "trigger_type": "intent_threshold",
            "trigger_config": {"min_intent_probability": 0.75},
            "action_sequence": [{"type": "comment", "goal": "engage"}],
            "max_runs_per_day": 5,
            "require_human_approval": True,
        },
    )
    assert create.status_code == 201, create.text
    pid = create.json()["id"]
    assert create.json()["enabled"] is True

    # Patch: disable
    patch = await client.patch(
        f"/api/v1/playbooks/{pid}",
        headers=auth_headers,
        json={"enabled": False, "max_runs_per_day": 25},
    )
    assert patch.status_code == 200
    assert patch.json()["enabled"] is False
    assert patch.json()["max_runs_per_day"] == 25
    assert patch.json()["name"] == name  # unchanged fields preserved

    # Delete
    delete = await client.delete(f"/api/v1/playbooks/{pid}", headers=auth_headers)
    assert delete.status_code == 204

    # Re-delete is 404
    redelete = await client.delete(f"/api/v1/playbooks/{pid}", headers=auth_headers)
    assert redelete.status_code == 404


@pytest.mark.asyncio
async def test_playbook_simulate_completes(client: AsyncClient, auth_headers: dict):
    listing = await client.get("/api/v1/playbooks/", headers=auth_headers)
    pid = listing.json()["items"][0]["id"]
    sim = await client.post(
        f"/api/v1/playbooks/{pid}/simulate", headers=auth_headers
    )
    assert sim.status_code == 200
    body = sim.json()
    assert body["state"] == "completed"
    assert body["completed_at"] is not None  # B9.3 fix
    assert len(body["execution_log"]) >= 1
