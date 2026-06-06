import asyncio
import logging
from typing import Any

import asyncpraw
import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


class PublicRedditClient:
    """Unauthenticated Reddit fetch with an automatic free fallback.

    Tries Reddit's own public JSON endpoints first (any URL + ``.json``, no
    OAuth, ~60 req/min). Reddit aggressively 403-blocks datacenter/cloud IPs
    with an anti-bot HTML page, which is why server-side ingestion was
    returning nothing. When that happens we fall back to PullPush
    (https://pullpush.io), a free, keyless Pushshift-successor search API that
    returns the same submission/comment object shape Reddit does.

    No paid Reddit account or registered app is required for either path.
    """

    BASE_URL = "https://www.reddit.com"
    PULLPUSH_URL = "https://api.pullpush.io"
    DEFAULT_USER_AGENT = "Foresignal/1.0 (signal ingest; +https://foresignal.io)"
    # PullPush is slow (~seconds/call) AND rate-limited (HTTP 429 above a
    # couple requests/sec). Keep concurrency low to avoid tripping 429, and
    # cap how many posts we enrich with comments — comment search is the
    # slowest, most rate-limited endpoint, so fetching it for *every* post is
    # what turned one org's ingest into many minutes. Posts are the primary
    # signal; comments are a bounded best-effort extra.
    MAX_CONCURRENCY = 3
    COMMENT_POST_CAP = 12

    def __init__(self) -> None:
        ua = settings.REDDIT_USER_AGENT or self.DEFAULT_USER_AGENT
        self._client = httpx.AsyncClient(
            timeout=20.0,
            headers={"User-Agent": ua, "Accept": "application/json"},
            follow_redirects=True,
        )
        # Circuit breaker: once Reddit 403/429-blocks us (the norm on cloud IPs),
        # stop hitting reddit.com for the rest of this client's life and go
        # straight to PullPush. Without this, every submission/comment lookup
        # pays a wasted blocked round-trip before falling back, turning one
        # org's ingest into many minutes of dead requests.
        self._reddit_blocked = False

    @staticmethod
    def _normalize_subreddit(name: str) -> str:
        """Strip a leading ``r/`` / ``/r/`` so stored names like ``r/SaaS`` work.

        Both the reddit.com path and PullPush's ``subreddit`` param expect the
        bare name; a stray ``r/`` yields ``/r/r/SaaS`` (404) or an empty result.
        """
        return name.strip().lstrip("/").removeprefix("r/").strip("/")

    async def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any] | None:
        if self._reddit_blocked:
            return None
        try:
            r = await self._client.get(f"{self.BASE_URL}{path}", params=params)
            r.raise_for_status()
            return r.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in (403, 429):
                if not self._reddit_blocked:
                    logger.info(
                        "Reddit public endpoint blocked (HTTP %s); using PullPush "
                        "for the rest of this run", exc.response.status_code,
                    )
                self._reddit_blocked = True
            else:
                logger.debug("Reddit public fetch failed for %s: %s", path, exc)
            return None
        except Exception as exc:
            # Transient (timeout, connection); fall back for this call only.
            logger.debug("Reddit public fetch failed for %s: %s", path, exc)
            return None

    async def _pullpush_get(self, kind: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        """Query a PullPush search endpoint (``submission`` or ``comment``).

        PullPush comment search is noticeably slower than submission search, so
        we allow a longer per-request timeout here. Best-effort: any failure
        returns an empty list so ingestion degrades gracefully.
        """
        url = f"{self.PULLPUSH_URL}/reddit/search/{kind}/"
        for attempt in range(3):
            try:
                r = await self._client.get(url, params=params, timeout=45.0)
                if r.status_code == 429 and attempt < 2:
                    # Rate limited: back off and retry rather than dropping the
                    # result. Linear backoff is enough for PullPush's window.
                    await asyncio.sleep(2.0 * (attempt + 1))
                    continue
                r.raise_for_status()
                data = r.json()
                return data.get("data", []) if isinstance(data, dict) else []
            except Exception as exc:
                if attempt < 2:
                    await asyncio.sleep(1.0)
                    continue
                logger.warning("PullPush %s fetch failed: %s", kind, exc)
                return []
        return []

    async def search(
        self,
        *,
        subreddit: str,
        keyword: str,
        limit: int = 25,
        sort: str = "new",
    ) -> list[dict[str, Any]]:
        size = min(limit, 100)
        data = await self._get_json(
            f"/r/{subreddit}/search.json",
            params={
                "q": keyword,
                "restrict_sr": "on",
                "sort": sort,
                "limit": size,
                "t": "month",
            },
        )
        if data and "data" in data:
            posts = [c.get("data", {}) for c in data["data"].get("children", []) if c.get("kind") == "t3"]
            if posts:
                return posts

        # Reddit returned nothing (typically a 403 anti-bot block on cloud IPs):
        # fall back to PullPush, which returns native submission objects.
        return await self._pullpush_get(
            "submission",
            {"q": keyword, "subreddit": subreddit, "size": size, "sort": "desc"},
        )

    async def top_comments(self, *, subreddit: str, post_id: str, limit: int = 5) -> list[dict[str, Any]]:
        data = await self._get_json(
            f"/r/{subreddit}/comments/{post_id}.json",
            params={"sort": "top", "limit": limit, "depth": 1},
        )
        if isinstance(data, list) and len(data) >= 2:
            comments_listing = data[1].get("data", {}).get("children", [])
            comments = [c.get("data", {}) for c in comments_listing if c.get("kind") == "t1"]
            if comments:
                return comments[:limit]

        # Fallback: PullPush comment search scoped to this submission's link_id.
        comments = await self._pullpush_get(
            "comment",
            {"link_id": post_id, "size": limit, "sort": "desc"},
        )
        return comments[:limit]

    async def scrape_reddit(
        self,
        *,
        subreddits: list[str],
        keywords: list[str],
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """Return signals in the dict shape ingest_signal() expects.

        Iterates (subreddit, keyword) pairs, normalizes posts and top comments.
        """
        subs = [s for s in (self._normalize_subreddit(s) for s in subreddits) if s]
        if not subs or not keywords:
            return []
        per_query = max(1, limit // max(1, len(subs) * len(keywords)))
        sem = asyncio.Semaphore(self.MAX_CONCURRENCY)

        async def _search(sub: str, kw: str) -> tuple[str, str, list[dict[str, Any]]]:
            async with sem:
                return sub, kw, await self.search(subreddit=sub, keyword=kw, limit=per_query)

        search_results = await asyncio.gather(
            *(_search(sub, kw) for sub in subs for kw in keywords)
        )

        signals: list[dict[str, Any]] = []
        # (sub, post_url, post) for each post we still need comments for.
        comment_jobs: list[tuple[str, str, dict[str, Any]]] = []

        for sub, kw, posts in search_results:
            for post in posts:
                permalink = post.get("permalink", "")
                url = f"{self.BASE_URL}{permalink}" if permalink else post.get("url", "")
                signals.append({
                    "platform": "reddit",
                    "content": (post.get("title", "") + ("\n\n" + post["selftext"] if post.get("selftext") else "")).strip(),
                    "url": url,
                    "author_handle": post.get("author") or "[deleted]",
                    "engagement_context": "post",
                    "platform_metadata": {
                        "subreddit": post.get("subreddit") or sub,
                        "score": post.get("score", 0),
                        "num_comments": post.get("num_comments", 0),
                        "upvote_ratio": post.get("upvote_ratio", 0),
                        "created_utc": post.get("created_utc", 0),
                        "is_self": post.get("is_self", False),
                        "link_flair_text": post.get("link_flair_text"),
                        "matched_keyword": kw,
                    },
                    "source_timestamp_utc": post.get("created_utc", 0),
                })
                if post.get("id") and len(comment_jobs) < self.COMMENT_POST_CAP:
                    comment_jobs.append((sub, url, post))

        async def _fetch_comments(sub: str, url: str, post: dict[str, Any]):
            async with sem:
                comments = await self.top_comments(subreddit=sub, post_id=post["id"], limit=3)
            return url, post, comments

        comment_results = await asyncio.gather(
            *(_fetch_comments(sub, url, post) for sub, url, post in comment_jobs)
        )

        for url, post, comments in comment_results:
            for comment in comments:
                c_permalink = comment.get("permalink", "")
                c_url = f"{self.BASE_URL}{c_permalink}" if c_permalink else url
                signals.append({
                    "platform": "reddit",
                    "content": comment.get("body", ""),
                    "url": c_url,
                    "author_handle": comment.get("author") or "[deleted]",
                    "engagement_context": "comment",
                    "platform_metadata": {
                        "subreddit": comment.get("subreddit") or post.get("subreddit"),
                        "score": comment.get("score", 0),
                        "parent_title": post.get("title", ""),
                        "created_utc": comment.get("created_utc", 0),
                    },
                    "source_timestamp_utc": comment.get("created_utc", 0),
                })

        return signals

    async def close(self) -> None:
        await self._client.aclose()


class RedditClient:
    def __init__(self) -> None:
        self.reddit = asyncpraw.Reddit(
            client_id=settings.REDDIT_CLIENT_ID,
            client_secret=settings.REDDIT_CLIENT_SECRET,
            user_agent=settings.REDDIT_USER_AGENT,
        )

    async def fetch_signals(
        self,
        subreddits: list[str],
        keywords: list[str],
        limit: int = 100,
    ) -> list[dict]:
        """Fetch signals from Reddit matching keywords in specified subreddits."""
        signals: list[dict] = []

        for subreddit_name in subreddits:
            subreddit = await self.reddit.subreddit(subreddit_name)

            for keyword in keywords:
                async for submission in subreddit.search(
                    keyword, limit=limit, sort="new"
                ):
                    signal = {
                        "platform": "reddit",
                        "content": (
                            f"{submission.title}\n\n{submission.selftext}"
                            if submission.selftext
                            else submission.title
                        ),
                        "url": f"https://reddit.com{submission.permalink}",
                        "author_handle": (
                            str(submission.author)
                            if submission.author
                            else "[deleted]"
                        ),
                        "engagement_context": "post",
                        "platform_metadata": {
                            "subreddit": subreddit_name,
                            "score": submission.score,
                            "num_comments": submission.num_comments,
                            "upvote_ratio": submission.upvote_ratio,
                            "created_utc": submission.created_utc,
                            "is_self": submission.is_self,
                            "link_flair_text": submission.link_flair_text,
                        },
                        "source_timestamp_utc": submission.created_utc,
                    }
                    signals.append(signal)

                    # Also fetch top comments for richer signals
                    submission.comment_sort = "best"
                    await submission.load()
                    for comment in submission.comments[:5]:
                        if hasattr(comment, "body"):
                            comment_signal = {
                                "platform": "reddit",
                                "content": comment.body,
                                "url": f"https://reddit.com{comment.permalink}",
                                "author_handle": (
                                    str(comment.author)
                                    if comment.author
                                    else "[deleted]"
                                ),
                                "engagement_context": "comment",
                                "platform_metadata": {
                                    "subreddit": subreddit_name,
                                    "score": comment.score,
                                    "parent_title": submission.title,
                                    "thread_depth": comment.depth,
                                    "created_utc": comment.created_utc,
                                },
                                "source_timestamp_utc": comment.created_utc,
                            }
                            signals.append(comment_signal)

        await self.reddit.close()
        return signals
