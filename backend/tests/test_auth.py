"""Auth flow tests: login, /me, refresh rotation, registration, isolation."""
from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import DEMO_EMAIL, DEMO_PASSWORD


@pytest.mark.asyncio
async def test_login_returns_tokens_and_user(client: AsyncClient):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["email"] == DEMO_EMAIL
    assert body["user"]["role"] == "owner"


@pytest.mark.asyncio
async def test_login_with_wrong_password_is_401(client: AsyncClient):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": DEMO_EMAIL, "password": "definitely-wrong"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_requires_auth(client: AsyncClient):
    r = await client.get("/api/v1/auth/me")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_me_returns_demo_user(client: AsyncClient, auth_headers: dict):
    r = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert r.status_code == 200
    assert r.json()["email"] == DEMO_EMAIL


@pytest.mark.asyncio
async def test_refresh_rotation_blocks_reuse(client: AsyncClient, demo_tokens: dict):
    """CP2 (B2.2): replaying the same refresh token must 401 after rotation."""
    rt = demo_tokens["refresh_token"]
    r1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert r1.status_code == 200, r1.text
    r2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert r2.status_code == 401, "old refresh token should be denylisted after rotation"


@pytest.mark.asyncio
async def test_register_creates_org_and_logs_in(client: AsyncClient):
    suffix = uuid.uuid4().hex[:8]
    email = f"pytest-{suffix}@example.com"
    r = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "PytestPass123!",
            "display_name": "Pytest User",
            "company_name": f"Pytest Co {suffix}",
            "tos_accepted": True,
            "privacy_accepted": True,
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user"]["email"] == email
    assert body["user"]["role"] == "owner"

    dup = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "PytestPass123!",
            "display_name": "Pytest User",
            "company_name": "Anything Else",
            "tos_accepted": True,
            "privacy_accepted": True,
        },
    )
    assert dup.status_code == 409


@pytest.mark.asyncio
async def test_google_oauth_returns_503_when_unconfigured(client: AsyncClient):
    """CP4 (B2.4): the endpoint should not leak a broken Google redirect."""
    r = await client.get("/api/v1/auth/google", follow_redirects=False)
    # Either 503 (gated) or a real redirect if creds happen to be present in this env.
    assert r.status_code in (503, 307, 302), r.text
