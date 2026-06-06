"""HackerNews ingestion via the public Firebase REST API.

Free, no auth, no rate limit. Endpoints:
  GET /v0/topstories.json        -> [id, id, id, ...]
  GET /v0/newstories.json        -> [id, id, ...]
  GET /v0/askstories.json        -> [id, id, ...] (Ask HN, richest buying-intent feed)
  GET /v0/item/{id}.json         -> {id, type, by, time, text, title, url, kids: [child_id, ...]}

We pull recent Ask/Show/new stories, keyword-filter them, then expand top
comments. Returns dicts in the shape ingest_signal() expects.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class HackerNewsClient:
    BASE_URL = "https://hacker-news.firebaseio.com/v0"
    ITEM_URL = "https://news.ycombinator.com/item?id={item_id}"

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            timeout=15.0,
            headers={"Accept": "application/json"},
        )

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str) -> Any:
        try:
            r = await self._client.get(f"{self.BASE_URL}{path}")
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            logger.warning("HN fetch failed for %s: %s", path, exc)
            return None

    async def _ids(self, feed: str) -> list[int]:
        data = await self._get(f"/{feed}stories.json")
        return data or []

    async def _item(self, item_id: int) -> dict[str, Any] | None:
        data = await self._get(f"/item/{item_id}.json")
        if isinstance(data, dict):
            return data
        return None

    async def _items(self, ids: list[int]) -> list[dict[str, Any]]:
        if not ids:
            return []
        results = await asyncio.gather(*(self._item(i) for i in ids))
        return [r for r in results if r]

    @staticmethod
    def _matches(text: str, keywords: list[str]) -> bool:
        if not keywords:
            return True
        lc = (text or "").lower()
        return any(kw.lower() in lc for kw in keywords)

    @staticmethod
    def _to_signal(item: dict[str, Any], *, context: str, matched_keyword: str | None = None,
                   parent: dict[str, Any] | None = None) -> dict[str, Any] | None:
        item_id = item.get("id")
        if not item_id:
            return None
        if item.get("dead") or item.get("deleted"):
            return None

        if context == "post":
            content_parts = [item.get("title") or ""]
            if item.get("text"):
                content_parts.append(item["text"])
            content = "\n\n".join(p for p in content_parts if p).strip()
        else:
            content = (item.get("text") or "").strip()

        if not content:
            return None

        return {
            "platform": "hackernews",
            "content": content,
            "url": HackerNewsClient.ITEM_URL.format(item_id=item_id),
            "author_handle": item.get("by") or "[deleted]",
            "engagement_context": context,
            "platform_metadata": {
                "hn_id": item_id,
                "type": item.get("type"),
                "score": item.get("score"),
                "descendants": item.get("descendants"),
                "external_url": item.get("url"),
                "parent_id": item.get("parent"),
                "parent_title": (parent or {}).get("title"),
                "matched_keyword": matched_keyword,
            },
            "source_timestamp_utc": item.get("time", 0),
        }

    async def scrape_hackernews(
        self,
        *,
        keywords: list[str],
        feeds: list[str] | None = None,
        limit: int = 50,
        comments_per_post: int = 3,
    ) -> list[dict[str, Any]]:
        """Pull recent items from selected HN feeds and filter by keywords.

        feeds: any of {"top", "new", "ask", "show"}; default ["top", "ask", "new"]
        limit: max number of stories scanned per feed before keyword filter
        comments_per_post: how many top comments to attach per matched post
        """
        feeds = feeds or ["top", "ask", "new"]
        all_ids: list[int] = []
        for feed in feeds:
            ids = await self._ids(feed)
            all_ids.extend(ids[:limit])

        # dedupe IDs while preserving order
        seen: set[int] = set()
        unique_ids = [i for i in all_ids if not (i in seen or seen.add(i))]

        stories = await self._items(unique_ids)

        signals: list[dict[str, Any]] = []
        for story in stories:
            haystack = " ".join(filter(None, [story.get("title"), story.get("text")]))
            matched_kw = next((kw for kw in keywords if kw.lower() in haystack.lower()), None)
            if keywords and not matched_kw:
                continue

            post_signal = self._to_signal(story, context="post", matched_keyword=matched_kw)
            if not post_signal:
                continue
            signals.append(post_signal)

            kids = (story.get("kids") or [])[:comments_per_post]
            comments = await self._items(kids)
            for comment in comments:
                c_signal = self._to_signal(
                    comment, context="comment", matched_keyword=matched_kw, parent=story
                )
                if c_signal:
                    signals.append(c_signal)

        return signals
