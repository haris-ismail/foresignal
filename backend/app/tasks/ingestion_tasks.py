import asyncio
import logging
import uuid

from sqlalchemy import select

from app.core.config import settings
from app.core.database import get_celery_session
from app.integrations.github import GitHubIssuesClient
from app.integrations.hackernews import HackerNewsClient
from app.integrations.reddit import PublicRedditClient
from app.models.organization import Organization
from app.services.signal_service import ingest_signal
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


def _run_async(coro):
    """Run an async coroutine from synchronous Celery task context."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def _reddit_creds_present() -> bool:
    return bool(
        settings.REDDIT_CLIENT_ID
        and settings.REDDIT_CLIENT_SECRET
        and not settings.REDDIT_CLIENT_ID.startswith("your-")
    )


async def _ingest_reddit(_subreddits: list[str], _keywords: list[str], limit: int) -> list[dict]:
    if not _subreddits or not _keywords:
        return []
    client = PublicRedditClient()
    try:
        return await client.scrape_reddit(
            subreddits=_subreddits, keywords=_keywords, limit=limit,
        )
    finally:
        await client.close()


async def _ingest_hn(_keywords: list[str], _feeds: list[str], limit: int) -> list[dict]:
    if not _keywords:
        return []
    client = HackerNewsClient()
    try:
        return await client.scrape_hackernews(
            keywords=_keywords, feeds=_feeds or ["top", "ask", "new"], limit=limit,
        )
    finally:
        await client.close()


async def _ingest_github(_repos: list[str], _keywords: list[str], limit: int) -> list[dict]:
    if not _repos:
        return []
    client = GitHubIssuesClient()
    try:
        return await client.scrape_github_issues(
            repos=_repos, keywords=_keywords or [], per_repo_limit=limit,
        )
    finally:
        await client.close()


@celery_app.task(
    name="app.tasks.ingestion_tasks.run_signal_ingestion",
    bind=True,
    max_retries=3,
    default_retry_delay=60,
)
def run_signal_ingestion(
    self,
    org_id: str,
    subreddits: list[str] | None = None,
    keywords: list[str] | None = None,
    hn_feeds: list[str] | None = None,
    github_repos: list[str] | None = None,
    sources: list[str] | None = None,
    limit: int = 50,
):
    """Fetch signals from configured sources for an org and ingest them.

    Source dispatch:
      - "reddit"     -> PublicRedditClient: tries Reddit's unauth JSON, then
                        falls back to PullPush (free, keyless) when Reddit
                        403-blocks the host. No Reddit account/app required.
      - "hackernews" -> HackerNewsClient (Firebase REST, free, no auth).
      - "github"     -> GitHubIssuesClient (REST, optional GITHUB_TOKEN).

    `sources` defaults to ["hackernews", "github", "reddit"] filtered by what
    the org's icp_config has data for.
    """
    logger.info("Starting signal ingestion for org %s", org_id)

    async def _ingest():
        async with get_celery_session() as db:
            try:
                org_uuid = uuid.UUID(org_id)

                result = await db.execute(
                    select(Organization).where(Organization.id == org_uuid)
                )
                org = result.scalars().first()
                if org is None:
                    logger.error("Organization %s not found", org_id)
                    return 0
                icp = org.icp_config or {}

                _subreddits = subreddits if subreddits is not None else icp.get("subreddits", [])
                _keywords = keywords if keywords is not None else icp.get("keywords", [])
                # An explicit `keywords` override from the caller (e.g. the
                # manual /ingest form) must win for HN too; otherwise a stored
                # hn_keywords silently shadows whatever the user just typed.
                if keywords is not None:
                    _hn_keywords = keywords
                else:
                    _hn_keywords = icp.get("hn_keywords") or icp.get("keywords", [])
                # Include the curated `top` feed by default: `new` is a raw
                # firehose and `ask` is tiny (~30 items), so niche B2B keywords
                # rarely surface there. `top` is where relevant stories live.
                _hn_feeds = hn_feeds if hn_feeds is not None else icp.get("hn_feeds", ["top", "ask", "new"])
                _github_repos = github_repos if github_repos is not None else icp.get("github_repos", [])
                _github_keywords = icp.get("github_keywords") or _keywords

                _sources = sources or ["hackernews", "github", "reddit"]

                all_signals: list[dict] = []

                if "hackernews" in _sources and _hn_keywords:
                    hn_signals = await _ingest_hn(_hn_keywords, _hn_feeds, limit)
                    logger.info("Fetched %d signals from HackerNews for org %s", len(hn_signals), org_id)
                    all_signals.extend(hn_signals)

                if "github" in _sources and _github_repos:
                    gh_signals = await _ingest_github(_github_repos, _github_keywords, limit)
                    logger.info("Fetched %d signals from GitHub for org %s", len(gh_signals), org_id)
                    all_signals.extend(gh_signals)

                if "reddit" in _sources and _subreddits and _keywords:
                    rd_signals = await _ingest_reddit(_subreddits, _keywords, limit)
                    logger.info("Fetched %d signals from Reddit for org %s", len(rd_signals), org_id)
                    all_signals.extend(rd_signals)

                if not all_signals:
                    logger.warning(
                        "No signals fetched for org %s (sources=%s)", org_id, _sources
                    )
                    return 0

                ingested_count = 0
                ingested_ids: list[str] = []
                for raw_signal in all_signals:
                    try:
                        sig = await ingest_signal(db, org_uuid, raw_signal)
                        ingested_count += 1
                        if sig and sig.signal_id:
                            ingested_ids.append(str(sig.signal_id))
                    except Exception:
                        logger.exception(
                            "Failed to ingest signal: %s", raw_signal.get("url")
                        )

                await db.commit()
                logger.info(
                    "Ingested %d signals for org %s", ingested_count, org_id
                )

                # Fan out per-signal Neo4j sync. Best-effort; the task swallows
                # errors so a graph outage doesn't poison ingestion stats.
                for sid in ingested_ids:
                    sync_signal_to_neo4j.delay(sid, org_id)

                return ingested_count

            except Exception:
                await db.rollback()
                raise

    try:
        return _run_async(_ingest())
    except Exception as exc:
        logger.exception("Signal ingestion failed for org %s", org_id)
        raise self.retry(exc=exc)


@celery_app.task(
    name="app.tasks.ingestion_tasks.schedule_ingestion_for_all_orgs",
)
def schedule_ingestion_for_all_orgs():
    """Iterate all organizations and dispatch ingestion tasks for each."""
    logger.info("Scheduling signal ingestion for all organizations")

    async def _schedule():
        async with get_celery_session() as db:
            result = await db.execute(select(Organization))
            orgs = result.scalars().all()
            count = 0
            for org in orgs:
                icp = org.icp_config or {}
                # Dispatch if the org has at least one configured source
                if (
                    (icp.get("hn_keywords") or icp.get("keywords"))
                    or icp.get("github_repos")
                    or (icp.get("subreddits") and icp.get("keywords"))
                ):
                    run_signal_ingestion.delay(str(org.id))
                    count += 1
            return count

    count = _run_async(_schedule())
    logger.info("Dispatched ingestion for %d organizations", count)
    return count


@celery_app.task(
    name="app.tasks.ingestion_tasks.sync_signal_to_neo4j",
    bind=True,
    max_retries=2,
    default_retry_delay=30,
    ignore_result=True,
)
def sync_signal_to_neo4j(self, signal_id: str, org_id: str):
    """Mirror a freshly-ingested signal into the prospect graph.

    Each call is best-effort: failure here must not block the ingest pipeline,
    so we swallow errors after the celery retries are exhausted.
    """
    from app.integrations import neo4j_client
    from app.models.prospect import Prospect
    from app.models.signal import Signal as SignalModel

    if not neo4j_client.is_configured():
        return

    async def _sync():
        async with get_celery_session() as db:
            sig = (
                await db.execute(
                    select(SignalModel).where(SignalModel.signal_id == uuid.UUID(signal_id))
                )
            ).scalars().first()
            if sig is None:
                return
            prospect = (
                await db.execute(
                    select(Prospect).where(
                        Prospect.org_id == sig.org_id,
                        Prospect.author_handle == sig.author_handle,
                        Prospect.platform == sig.platform,
                    )
                )
            ).scalars().first()
            if prospect is None:
                # Prospect rows are created by the scoring pipeline, not by
                # ingest_signal. Skip until they exist; another sync round
                # will pick it up.
                return
            client = neo4j_client.get_neo4j_client()
            await client.upsert_prospect(
                prospect_id=str(prospect.id),
                handle=prospect.author_handle,
                platform=prospect.platform.value if hasattr(prospect.platform, "value") else str(prospect.platform),
                org_id=str(prospect.org_id),
                company=prospect.company,
            )
            meta = sig.platform_metadata or {}
            community = None
            if sig.platform.value == "reddit" and meta.get("subreddit"):
                community = f"reddit:{meta['subreddit']}"
            elif sig.platform.value == "hackernews":
                community = "hackernews:frontpage"
            elif sig.platform.value == "github" and meta.get("repo"):
                community = f"github:{meta['repo']}"
            if not community:
                return
            anchor_map = {
                "reddit:SaaS": f"customer:{org_id}:saas-champion",
                "hackernews:frontpage": f"customer:{org_id}:hn-evangelist",
                "github:twentyhq/twenty": f"customer:{org_id}:gh-contributor",
            }
            anchor_id = anchor_map.get(community)
            if anchor_id:
                await client.link_coactivity(
                    prospect_a_id=str(prospect.id),
                    prospect_b_id=anchor_id,
                    context=community,
                    weight=1.0,
                )

    try:
        _run_async(_sync())
    except Exception as exc:
        logger.warning("Neo4j sync failed for signal %s: %s", signal_id, exc)
        try:
            raise self.retry(exc=exc)
        except Exception:
            return
