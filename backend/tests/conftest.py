"""Shared fixtures for Foresignal integration tests.

These tests hit the running FastAPI app via real HTTP against `BASE_URL`
(default http://localhost:8000). Run them while `docker compose up` is up —
they exercise the deployed stack including middleware, DB, Redis, Mailpit,
and Neo4j as configured.

Why not ASGITransport? Starlette's `BaseHTTPMiddleware` (used by our
RequestID + RequestLogging middleware) spawns the downstream app inside a
nested anyio task group. asyncpg connections opened outside that scope
fail with "attached to a different loop" when reused inside it. Real HTTP
sidesteps the issue entirely.
"""
from __future__ import annotations

import os

import pytest_asyncio
from httpx import AsyncClient

BASE_URL = os.environ.get("FORESIGNAL_TEST_BASE_URL", "http://localhost:8000")
DEMO_EMAIL = "demo@foresignal.io"
DEMO_PASSWORD = "demo1234"


@pytest_asyncio.fixture(loop_scope="function", scope="function")
async def client():
    async with AsyncClient(base_url=BASE_URL, timeout=30.0) as ac:
        yield ac


@pytest_asyncio.fixture(loop_scope="function", scope="function")
async def demo_tokens(client: AsyncClient) -> dict:
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD},
    )
    assert r.status_code == 200, f"demo login failed: {r.status_code} {r.text}"
    return r.json()


@pytest_asyncio.fixture(loop_scope="function", scope="function")
async def auth_headers(demo_tokens: dict) -> dict:
    return {"Authorization": f"Bearer {demo_tokens['access_token']}"}
