"""Cohere embeddings and reranking for semantic signal search.

Activates when COHERE_API_KEY is set. When unconfigured, embed() returns None
so callers fall back to lexical search. Rerank returns the input order.
"""
from __future__ import annotations

import logging
from typing import Sequence

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

EMBED_MODEL = "embed-english-v3.0"
RERANK_MODEL = "rerank-english-v3.0"
EMBED_DIMENSIONS = 1024  # embed-english-v3.0 output


def is_configured() -> bool:
    return bool(
        settings.COHERE_API_KEY and not settings.COHERE_API_KEY.startswith("your-")
    )


class CohereClient:
    BASE_URL = "https://api.cohere.ai/v1"

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=20.0,
                headers={
                    "Authorization": f"Bearer {settings.COHERE_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def embed(
        self,
        texts: Sequence[str],
        *,
        input_type: str = "search_document",
    ) -> list[list[float]] | None:
        if not is_configured() or not texts:
            return None
        try:
            client = await self._http()
            r = await client.post(
                f"{self.BASE_URL}/embed",
                json={
                    "texts": list(texts),
                    "model": EMBED_MODEL,
                    "input_type": input_type,
                    "embedding_types": ["float"],
                },
            )
            r.raise_for_status()
            data = r.json()
            return data.get("embeddings", {}).get("float") or data.get("embeddings")
        except Exception as exc:
            logger.warning("Cohere embed failed: %s", exc)
            return None

    async def rerank(
        self,
        *,
        query: str,
        documents: Sequence[str],
        top_n: int | None = None,
    ) -> list[dict] | None:
        if not is_configured() or not documents:
            return None
        try:
            client = await self._http()
            r = await client.post(
                f"{self.BASE_URL}/rerank",
                json={
                    "model": RERANK_MODEL,
                    "query": query,
                    "documents": list(documents),
                    "top_n": top_n or len(documents),
                },
            )
            r.raise_for_status()
            return r.json().get("results", [])
        except Exception as exc:
            logger.warning("Cohere rerank failed: %s", exc)
            return None

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


_client: CohereClient | None = None


def get_cohere_client() -> CohereClient:
    global _client
    if _client is None:
        _client = CohereClient()
    return _client
