"""Neo4j client for prospect-graph warm-intro discovery.

Activates when NEO4J_URI, NEO4J_USERNAME, and NEO4J_PASSWORD are set.
When unconfigured, the client is a graceful no-op so the rest of the
pipeline continues to work.
"""
from __future__ import annotations

import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(
        settings.NEO4J_URI
        and settings.NEO4J_USERNAME
        and settings.NEO4J_PASSWORD
        and not settings.NEO4J_PASSWORD.startswith("your-")
    )


class Neo4jClient:
    """Thin async wrapper around the official Neo4j driver.

    All methods return empty/None results when the driver is not configured.
    """

    def __init__(self) -> None:
        self._driver: Any = None
        self._attempted = False

    async def _ensure_driver(self) -> Any:
        if self._driver is not None or self._attempted:
            return self._driver
        self._attempted = True
        if not is_configured():
            return None
        try:
            from neo4j import AsyncGraphDatabase

            self._driver = AsyncGraphDatabase.driver(
                settings.NEO4J_URI,
                auth=(settings.NEO4J_USERNAME, settings.NEO4J_PASSWORD),
            )
            await self._driver.verify_connectivity()
            return self._driver
        except Exception as exc:
            logger.warning("Neo4j driver unavailable: %s", exc)
            self._driver = None
            return None

    async def ping(self) -> bool:
        driver = await self._ensure_driver()
        if driver is None:
            return False
        try:
            await driver.verify_connectivity()
            return True
        except Exception:
            return False

    async def upsert_prospect(
        self,
        *,
        prospect_id: str,
        handle: str,
        platform: str,
        org_id: str,
        company: str | None = None,
    ) -> bool:
        driver = await self._ensure_driver()
        if driver is None:
            return False
        async with driver.session() as session:
            await session.run(
                """
                MERGE (p:Prospect {id: $pid})
                SET p.handle = $handle,
                    p.platform = $platform,
                    p.org_id = $org_id,
                    p.company = $company,
                    p.updated_at = datetime()
                """,
                pid=prospect_id,
                handle=handle,
                platform=platform,
                org_id=org_id,
                company=company,
            )
        return True

    async def link_coactivity(
        self, *, prospect_a_id: str, prospect_b_id: str, context: str, weight: float = 1.0
    ) -> bool:
        """Record co-activity (co-comment, shared subreddit, mutual follow)."""
        driver = await self._ensure_driver()
        if driver is None:
            return False
        async with driver.session() as session:
            # Use a WITH between MATCHes so the planner doesn't see the two
            # node patterns as a cartesian product. Semantically identical,
            # silences the perf-info warning and scales better.
            await session.run(
                """
                MATCH (a:Prospect {id: $a})
                WITH a
                MATCH (b:Prospect {id: $b})
                MERGE (a)-[r:CO_ACTIVITY {context: $ctx}]-(b)
                ON CREATE SET r.weight = $w, r.created_at = datetime()
                ON MATCH SET r.weight = coalesce(r.weight, 0) + $w,
                             r.updated_at = datetime()
                """,
                a=prospect_a_id,
                b=prospect_b_id,
                ctx=context,
                w=weight,
            )
        return True

    async def find_warm_paths(
        self, *, prospect_id: str, org_id: str, max_depth: int = 3, limit: int = 5
    ) -> list[dict[str, Any]]:
        """Find paths between a target prospect and any member of our customer network.

        Looks for chains: prospect --[CO_ACTIVITY|WORKED_WITH|SHARED_COMMUNITY]-- customer-contact
        Returns ranked by path strength.
        """
        driver = await self._ensure_driver()
        if driver is None:
            return []
        async with driver.session() as session:
            records = await (
                await session.run(
                    """
                    MATCH path = (target:Prospect {id: $pid})-[*1..$depth]-(bridge:Prospect)
                    WHERE bridge.is_customer = true AND bridge.org_id = $org_id
                    WITH path, length(path) as len,
                         reduce(w = 0.0, r in relationships(path) | w + coalesce(r.weight, 1.0)) as strength
                    RETURN path, len, strength
                    ORDER BY strength DESC, len ASC
                    LIMIT $lim
                    """,
                    pid=prospect_id,
                    depth=max_depth,
                    org_id=org_id,
                    lim=limit,
                )
            ).data()
        return records

    async def list_warm_paths(self, *, org_id: str, limit: int = 10) -> list[dict[str, Any]]:
        """Top warm paths across the whole org, ordered by aggregate edge weight.

        Returns dicts shaped to feed network_service._path_dict so the API
        contract stays stable whether the warm paths come from Postgres or
        Neo4j.
        """
        driver = await self._ensure_driver()
        if driver is None:
            return []
        async with driver.session() as session:
            records = await (
                await session.run(
                    """
                    MATCH (target:Prospect {org_id: $org_id})-[r:CO_ACTIVITY]-(bridge:Prospect)
                    WHERE coalesce(bridge.is_customer, false) = true
                    WITH target, bridge, sum(coalesce(r.weight, 1.0)) AS strength
                    RETURN target.id AS prospect_id,
                           target.handle AS target_handle,
                           bridge.handle AS bridge_handle,
                           bridge.id AS bridge_id,
                           strength
                    ORDER BY strength DESC
                    LIMIT $lim
                    """,
                    org_id=org_id, lim=limit,
                )
            ).data()
        return records

    async def overview_counts(self, *, org_id: str) -> dict[str, int]:
        driver = await self._ensure_driver()
        if driver is None:
            return {"prospects": 0, "edges": 0, "customers": 0, "communities": 0}
        async with driver.session() as session:
            row = (
                await (
                    await session.run(
                        """
                        OPTIONAL MATCH (p:Prospect {org_id: $org_id})
                        WITH count(DISTINCT p) AS prospects, $org_id AS org_id
                        OPTIONAL MATCH (a:Prospect {org_id: org_id})-[r:CO_ACTIVITY]-(b:Prospect {org_id: org_id})
                        WITH prospects, count(DISTINCT r) AS edges, org_id
                        OPTIONAL MATCH (c:Prospect {org_id: org_id})
                        WHERE coalesce(c.is_customer, false) = true
                        WITH prospects, edges, count(DISTINCT c) AS customers, org_id
                        OPTIONAL MATCH (:Prospect {org_id: org_id})-[:IN_COMMUNITY]->(comm:Community)
                        RETURN prospects, edges, customers, count(DISTINCT comm) AS communities
                        """,
                        org_id=org_id,
                    )
                ).single()
            )
        if not row:
            return {"prospects": 0, "edges": 0, "customers": 0, "communities": 0}
        return {
            "prospects": row.get("prospects", 0),
            "edges": row.get("edges", 0),
            "customers": row.get("customers", 0),
            "communities": row.get("communities", 0),
        }

    async def close(self) -> None:
        if self._driver is not None:
            await self._driver.close()
            self._driver = None


_client: Neo4jClient | None = None


def get_neo4j_client() -> Neo4jClient:
    global _client
    if _client is None:
        _client = Neo4jClient()
    return _client
