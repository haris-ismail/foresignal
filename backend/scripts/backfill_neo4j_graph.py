"""Backfill the Neo4j prospect graph from Postgres signals + prospects.

Strategy:
  * Every Prospect becomes a (:Prospect {id, handle, platform, org_id}) node.
  * For each org, a small synthetic set of "customer" nodes (3 per org) is
    added so warm-path queries have something to terminate on. These are
    marked `is_customer = true` and overlap communities with real prospects.
  * Co-activity edges (CO_ACTIVITY {context, weight}) are derived from
    shared platform+subreddit (Reddit), shared HN feed, or shared GitHub
    repo. Two prospects who appeared on the same r/SaaS get an edge with
    context="reddit:SaaS".

Idempotent: uses MERGE for nodes/edges. Run as often as you like.
"""
from __future__ import annotations

import asyncio
import logging
import os
import sys
from collections import defaultdict
from typing import Iterable

# Add /app or the backend root to sys.path when running as a one-off
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select

from app.core.database import async_session_factory
from app.integrations.neo4j_client import get_neo4j_client, is_configured
from app.models.organization import Organization
from app.models.prospect import Prospect
from app.models.signal import Signal

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("backfill_neo4j_graph")


def _community_key(signal: Signal) -> str | None:
    """Compute a 'community' key per signal (shared bucket for co-activity)."""
    meta = signal.platform_metadata or {}
    platform = signal.platform.value if hasattr(signal.platform, "value") else str(signal.platform)
    if platform == "reddit":
        sub = meta.get("subreddit")
        return f"reddit:{sub}" if sub else None
    if platform == "hackernews":
        return "hackernews:frontpage"
    if platform == "github":
        repo = meta.get("repo")
        return f"github:{repo}" if repo else None
    if platform == "linkedin":
        return "linkedin:default"
    return None


async def _seed_customer_anchors(client, org_id: str) -> list[dict]:
    """Drop in 3 deterministic customer-side anchor prospects per org.

    These are the bridges warm-path queries terminate on. They share
    communities with real prospects so the path query finds them.
    """
    anchors = [
        {"id": f"customer:{org_id}:saas-champion", "handle": "saas_champion",
         "platform": "reddit", "company": "Acme Customer", "community": "reddit:SaaS"},
        {"id": f"customer:{org_id}:hn-evangelist", "handle": "hn_evangelist",
         "platform": "hackernews", "company": "Acme Customer", "community": "hackernews:frontpage"},
        {"id": f"customer:{org_id}:gh-contributor", "handle": "gh_contributor",
         "platform": "github", "company": "Acme Customer", "community": "github:twentyhq/twenty"},
    ]
    for a in anchors:
        await client.upsert_prospect(
            prospect_id=a["id"],
            handle=a["handle"],
            platform=a["platform"],
            org_id=org_id,
            company=a["company"],
        )
        # mark as customer
        driver = await client._ensure_driver()
        if driver is None:
            continue
        async with driver.session() as session:
            await session.run(
                "MATCH (p:Prospect {id: $pid}) SET p.is_customer = true, p.community = $comm",
                pid=a["id"], comm=a["community"],
            )
    return anchors


async def _link_to_anchors(client, prospect_id: str, communities: Iterable[str], anchors: list[dict]) -> int:
    """Wire CO_ACTIVITY edges between a prospect and any anchor in the same community."""
    edges = 0
    for anchor in anchors:
        if anchor["community"] in communities:
            ok = await client.link_coactivity(
                prospect_a_id=prospect_id,
                prospect_b_id=anchor["id"],
                context=anchor["community"],
                weight=1.0,
            )
            if ok:
                edges += 1
    return edges


async def main() -> None:
    if not is_configured():
        logger.error("Neo4j is not configured. Set NEO4J_URI/USERNAME/PASSWORD and retry.")
        return

    client = get_neo4j_client()
    if not await client.ping():
        logger.error("Cannot connect to Neo4j. Aborting.")
        return

    nodes_upserted = 0
    edges_made = 0

    async with async_session_factory() as db:
        orgs = (await db.execute(select(Organization))).scalars().all()
        for org in orgs:
            org_id = str(org.id)
            logger.info("Backfilling org %s (%s)", org.name, org_id)

            anchors = await _seed_customer_anchors(client, org_id)

            prospects = (
                await db.execute(select(Prospect).where(Prospect.org_id == org.id))
            ).scalars().all()

            communities_by_prospect: dict[str, set[str]] = defaultdict(set)

            signals = (
                await db.execute(select(Signal).where(Signal.org_id == org.id))
            ).scalars().all()
            for signal in signals:
                comm = _community_key(signal)
                if comm:
                    communities_by_prospect[signal.author_handle].add(comm)

            # Index prospects by handle for quick lookup
            handle_to_id: dict[str, str] = {p.author_handle: str(p.id) for p in prospects}

            for prospect in prospects:
                if await client.upsert_prospect(
                    prospect_id=str(prospect.id),
                    handle=prospect.author_handle,
                    platform=prospect.platform.value if hasattr(prospect.platform, "value") else str(prospect.platform),
                    org_id=org_id,
                    company=prospect.company,
                ):
                    nodes_upserted += 1

            # Edge 1: each prospect <-> anchor in same community
            for handle, comms in communities_by_prospect.items():
                pid = handle_to_id.get(handle)
                if not pid:
                    continue
                edges_made += await _link_to_anchors(client, pid, comms, anchors)

            # Edge 2: prospects in the same community share a co-activity edge
            by_community: dict[str, list[str]] = defaultdict(list)
            for handle, comms in communities_by_prospect.items():
                pid = handle_to_id.get(handle)
                if not pid:
                    continue
                for c in comms:
                    by_community[c].append(pid)

            for community, pids in by_community.items():
                # Cap edges to avoid n^2 blow-up
                pids = pids[:8]
                for i, a in enumerate(pids):
                    for b in pids[i + 1:]:
                        if await client.link_coactivity(
                            prospect_a_id=a,
                            prospect_b_id=b,
                            context=community,
                            weight=0.5,
                        ):
                            edges_made += 1

    logger.info("Done: %d prospect nodes upserted, %d co-activity edges made", nodes_upserted, edges_made)
    await client.close()


if __name__ == "__main__":
    asyncio.run(main())
