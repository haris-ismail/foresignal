"""Mem0 long-term prospect memory.

Activates when MEM0_API_KEY is set. When unconfigured, memory writes are
stored in the local ProspectMemory table only (degraded but functional).
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(settings.MEM0_API_KEY and not settings.MEM0_API_KEY.startswith("your-"))


class Mem0Client:
    """Wrapper around the Mem0 cloud API.

    Exposes add/search operations. When not configured, every call returns a
    no-op result so the ProspectMemory service can fall back to local storage.
    """

    BASE_URL = "https://api.mem0.ai/v1"

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Token {settings.MEM0_API_KEY}",
            "Content-Type": "application/json",
        }

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=15.0, headers=self._headers())
        return self._client

    async def add_memory(
        self,
        *,
        user_id: str,
        messages: list[dict[str, str]],
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        if not is_configured():
            return None
        try:
            client = await self._http()
            r = await client.post(
                f"{self.BASE_URL}/memories/",
                json={
                    "user_id": user_id,
                    "messages": messages,
                    "metadata": metadata or {},
                },
            )
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            logger.warning("Mem0 add failed: %s", exc)
            return None

    async def search(
        self, *, user_id: str, query: str, limit: int = 5
    ) -> list[dict[str, Any]]:
        if not is_configured():
            return []
        try:
            client = await self._http()
            r = await client.post(
                f"{self.BASE_URL}/memories/search/",
                json={"user_id": user_id, "query": query, "limit": limit},
            )
            r.raise_for_status()
            data = r.json()
            return data.get("results", []) if isinstance(data, dict) else data
        except Exception as exc:
            logger.warning("Mem0 search failed: %s", exc)
            return []

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


_client: Mem0Client | None = None


def get_mem0_client() -> Mem0Client:
    global _client
    if _client is None:
        _client = Mem0Client()
    return _client
