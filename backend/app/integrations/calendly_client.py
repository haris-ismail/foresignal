"""Calendly meeting scheduling integration.

Activates when CALENDLY_CLIENT_ID + CALENDLY_CLIENT_SECRET are set. The
workflow: generate a per-prospect scheduling link that the outreach message
can embed; listen to Calendly webhooks (validated with signing key) to mark
meetings on engagements and revenue outcomes.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(
        settings.CALENDLY_CLIENT_ID
        and settings.CALENDLY_CLIENT_SECRET
        and not settings.CALENDLY_CLIENT_ID.startswith("your-")
    )


def webhook_signature_valid(*, payload: bytes, signature_header: str) -> bool:
    if not settings.CALENDLY_WEBHOOK_SIGNING_KEY:
        return False
    try:
        parts = dict(
            seg.split("=", 1) for seg in signature_header.split(",") if "=" in seg
        )
        timestamp = parts.get("t", "")
        signature = parts.get("v1", "")
        signed_payload = f"{timestamp}.{payload.decode()}"
        expected = hmac.new(
            settings.CALENDLY_WEBHOOK_SIGNING_KEY.encode(),
            signed_payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)
    except Exception:
        return False


class CalendlyClient:
    BASE_URL = "https://api.calendly.com"

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None
        self._access_token: str | None = None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=15.0)
        return self._client

    async def create_single_use_link(
        self, *, event_type_uri: str, max_event_count: int = 1
    ) -> str | None:
        """Generate a single-use scheduling link for this prospect."""
        if not is_configured() or not self._access_token:
            return None
        try:
            client = await self._http()
            r = await client.post(
                f"{self.BASE_URL}/scheduling_links",
                json={
                    "max_event_count": max_event_count,
                    "owner": event_type_uri,
                    "owner_type": "EventType",
                },
                headers={"Authorization": f"Bearer {self._access_token}"},
            )
            r.raise_for_status()
            return r.json().get("resource", {}).get("booking_url")
        except Exception as exc:
            logger.warning("Calendly link creation failed: %s", exc)
            return None

    def set_access_token(self, token: str) -> None:
        self._access_token = token

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


_client: CalendlyClient | None = None


def get_calendly_client() -> CalendlyClient:
    global _client
    if _client is None:
        _client = CalendlyClient()
    return _client
