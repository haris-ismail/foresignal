"""GitHub Issues / Discussions ingest via the REST API.

Unauthenticated: 60 req/hr per IP. With GITHUB_TOKEN (a free PAT) the limit
goes to 5000 req/hr, which is enough for periodic polling of dozens of
competitor repos.

Two complementary signal sources per repo:
  - Issues (REST): bugs + feature requests; "alternative to" / "missing X"
    language is strong buying-intent for the maintainer's product (and for
    competitors).
  - Discussions (GraphQL): general Q&A; often even higher buying-intent
    content but needs the graphql endpoint.

We focus on Issues for v1 (REST, simpler, broader coverage).
"""
from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    """Always usable; with a token rate limits are simply higher."""
    return True


class GitHubIssuesClient:
    BASE_URL = "https://api.github.com"

    def __init__(self) -> None:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Foresignal/1.0",
        }
        token = getattr(settings, "GITHUB_TOKEN", "") or ""
        if token and not token.startswith("your-"):
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.AsyncClient(timeout=20.0, headers=headers)

    async def close(self) -> None:
        await self._client.aclose()

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        try:
            r = await self._client.get(f"{self.BASE_URL}{path}", params=params)
            if r.status_code == 403 and "rate limit" in r.text.lower():
                logger.warning("GitHub rate-limited (set GITHUB_TOKEN to raise the cap)")
                return None
            r.raise_for_status()
            return r.json()
        except Exception as exc:
            logger.warning("GitHub fetch failed for %s: %s", path, exc)
            return None

    async def _repo_issues(self, repo: str, *, since_state: str = "all", per_page: int = 25) -> list[dict[str, Any]]:
        # repo format: "owner/name"
        data = await self._get(
            f"/repos/{repo}/issues",
            params={"state": since_state, "per_page": per_page, "sort": "created", "direction": "desc"},
        )
        if not isinstance(data, list):
            return []
        # Filter out PRs (the issues endpoint returns both)
        return [i for i in data if "pull_request" not in i]

    async def _issue_comments(self, repo: str, issue_number: int, limit: int = 3) -> list[dict[str, Any]]:
        data = await self._get(
            f"/repos/{repo}/issues/{issue_number}/comments",
            params={"per_page": limit, "sort": "created", "direction": "desc"},
        )
        if not isinstance(data, list):
            return []
        return data[:limit]

    @staticmethod
    def _matches(text: str, keywords: list[str]) -> tuple[bool, str | None]:
        if not keywords:
            return True, None
        lc = (text or "").lower()
        for kw in keywords:
            if kw.lower() in lc:
                return True, kw
        return False, None

    async def scrape_github_issues(
        self,
        *,
        repos: list[str],
        keywords: list[str],
        per_repo_limit: int = 20,
        comments_per_issue: int = 2,
    ) -> list[dict[str, Any]]:
        """Pull recent issues from competitor / ecosystem repos and filter by keywords.

        repos: list of "owner/name" strings (e.g. ["hubspot/HubSpot-API-Node", "salesforce/some-repo"])
        keywords: substring filters applied to issue title + body
        """
        signals: list[dict[str, Any]] = []

        for repo in repos:
            issues = await self._repo_issues(repo, per_page=per_repo_limit)
            for issue in issues:
                title = issue.get("title") or ""
                body = issue.get("body") or ""
                haystack = f"{title}\n\n{body}"
                matched, matched_kw = self._matches(haystack, keywords)
                if not matched:
                    continue

                user = (issue.get("user") or {}).get("login") or "[deleted]"
                signals.append({
                    "platform": "github",
                    "content": f"{title}\n\n{body}".strip(),
                    "url": issue.get("html_url", ""),
                    "author_handle": user,
                    "engagement_context": "post",
                    "platform_metadata": {
                        "repo": repo,
                        "issue_number": issue.get("number"),
                        "state": issue.get("state"),
                        "labels": [l.get("name") for l in (issue.get("labels") or [])],
                        "reactions": issue.get("reactions", {}).get("total_count", 0),
                        "comments": issue.get("comments", 0),
                        "matched_keyword": matched_kw,
                        "created_at": issue.get("created_at"),
                    },
                    "source_timestamp_utc": _to_epoch(issue.get("created_at")),
                })

                if issue.get("comments", 0) > 0 and comments_per_issue > 0:
                    comments = await self._issue_comments(repo, issue["number"], limit=comments_per_issue)
                    for comment in comments:
                        c_body = comment.get("body") or ""
                        if not c_body.strip():
                            continue
                        c_user = (comment.get("user") or {}).get("login") or "[deleted]"
                        signals.append({
                            "platform": "github",
                            "content": c_body.strip(),
                            "url": comment.get("html_url", ""),
                            "author_handle": c_user,
                            "engagement_context": "comment",
                            "platform_metadata": {
                                "repo": repo,
                                "issue_number": issue.get("number"),
                                "parent_title": title,
                                "matched_keyword": matched_kw,
                            },
                            "source_timestamp_utc": _to_epoch(comment.get("created_at")),
                        })

        return signals


def _to_epoch(iso: str | None) -> float:
    if not iso:
        return 0.0
    from datetime import datetime
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0
