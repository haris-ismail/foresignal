from __future__ import annotations

from uuid import UUID

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations import mem0_client, neo4j_client
from app.models.prospect import Prospect
from app.models.prospect_memory import MemoryType, ProspectMemory
from app.models.warm_path import WarmPath


async def get_network_overview(db: AsyncSession, org_id: UUID) -> dict:
    prospects = await db.execute(
        select(Prospect).where(Prospect.org_id == org_id).order_by(desc(Prospect.last_seen_at)).limit(20)
    )
    paths_pg = await db.execute(
        select(WarmPath).where(WarmPath.org_id == org_id).order_by(desc(WarmPath.strength_score)).limit(10)
    )

    neo4j_configured = neo4j_client.is_configured()
    graph_stats: dict | None = None
    live_paths: list[dict] = []
    if neo4j_configured:
        try:
            client = neo4j_client.get_neo4j_client()
            graph_stats = await client.overview_counts(org_id=str(org_id))
            raw_paths = await client.list_warm_paths(org_id=str(org_id), limit=10)
            live_paths = [
                {
                    "prospect_id": p.get("prospect_id"),
                    "target_handle": p.get("target_handle"),
                    "bridge_handle": p.get("bridge_handle"),
                    "bridge_id": p.get("bridge_id"),
                    "strength_score": round(float(p.get("strength", 0.0)), 3),
                    "source": "neo4j",
                }
                for p in raw_paths
            ]
        except Exception:
            graph_stats = None
            live_paths = []

    return {
        "neo4j_configured": neo4j_configured,
        "graph_stats": graph_stats,
        "prospects": [_prospect_dict(p) for p in prospects.scalars().all()],
        "warm_paths": [_path_dict(p) for p in paths_pg.scalars().all()],
        "live_warm_paths": live_paths,
        "coming_soon": None
        if neo4j_configured
        else "Add NEO4J_URI, NEO4J_USERNAME, and NEO4J_PASSWORD to compute warm-intro paths from community co-activity.",
    }


DEFAULT_MEMORY_QUERY = "buying context objections preferences timing budget decision-maker"


async def get_prospect_memory(
    db: AsyncSession,
    org_id: UUID,
    prospect_id: UUID,
    query: str | None = None,
) -> dict:
    result = await db.execute(
        select(ProspectMemory)
        .where(ProspectMemory.org_id == org_id, ProspectMemory.prospect_id == prospect_id)
        .order_by(desc(ProspectMemory.created_at))
        .limit(50)
    )
    local = result.scalars().all()
    remote = await mem0_client.get_mem0_client().search(
        user_id=str(prospect_id),
        query=query or DEFAULT_MEMORY_QUERY,
        limit=5,
    )
    return {
        "mem0_configured": mem0_client.is_configured(),
        "items": [_memory_dict(item) for item in local],
        "remote_items": remote,
        "query_used": query or DEFAULT_MEMORY_QUERY,
        "coming_soon": None
        if mem0_client.is_configured()
        else "Add MEM0_API_KEY to persist long-term prospect memory outside the database fallback.",
    }


async def add_local_memory(
    db: AsyncSession,
    *,
    org_id: UUID,
    prospect_id: UUID,
    memory_type: MemoryType,
    content: str,
    context: dict | None = None,
) -> ProspectMemory:
    remote = await mem0_client.get_mem0_client().add_memory(
        user_id=str(prospect_id),
        messages=[{"role": "user", "content": content}],
        metadata={"org_id": str(org_id), "memory_type": memory_type.value, **(context or {})},
    )
    item = ProspectMemory(
        org_id=org_id,
        prospect_id=prospect_id,
        memory_type=memory_type,
        content=content,
        context=context or {},
        mem0_id=_extract_mem0_id(remote),
    )
    db.add(item)
    await db.flush()
    return item


def _extract_mem0_id(remote: dict | list | None) -> str | None:
    """Pull the Mem0 record id from a POST /memories/ response.

    Mem0 returns one of these shapes (varies by API version / async mode):
      {"id": "..."}                                       # sync, legacy
      {"results": [{"id": "..."}]}                        # sync, newer
      [{"id": "...", "event": "ADD"}]                     # sync, list
      [{"event_id": "...", "status": "PENDING", ...}]     # async (current)

    For the async case the `event_id` is the queue identifier — the durable
    memory id is generated later. We store the event_id as a best-effort link
    so future GET-by-event tooling can backfill.
    """
    if not remote:
        return None
    candidates: list[dict] = []
    if isinstance(remote, dict):
        if remote.get("id") or remote.get("event_id"):
            candidates.append(remote)
        results = remote.get("results") or remote.get("data")
        if isinstance(results, list):
            candidates.extend(r for r in results if isinstance(r, dict))
    if isinstance(remote, list):
        candidates.extend(r for r in remote if isinstance(r, dict))
    for c in candidates:
        for key in ("id", "memory_id", "event_id"):
            if c.get(key):
                return str(c[key])
    return None


def _prospect_dict(prospect: Prospect) -> dict:
    return {
        "id": str(prospect.id),
        "author_handle": prospect.author_handle,
        "platform": prospect.platform.value if hasattr(prospect.platform, "value") else str(prospect.platform),
        "display_name": prospect.display_name,
        "company": prospect.company,
        "role_title": prospect.role_title,
        "last_seen_at": prospect.last_seen_at.isoformat() if prospect.last_seen_at else None,
    }


def _path_dict(path: WarmPath) -> dict:
    return {
        "id": str(path.id),
        "prospect_id": str(path.prospect_id),
        "path_nodes": path.path_nodes,
        "path_edges": path.path_edges,
        "path_length": path.path_length,
        "strength_score": path.strength_score,
        "last_computed_at": path.last_computed_at.isoformat(),
    }


def _memory_dict(item: ProspectMemory) -> dict:
    return {
        "id": str(item.id),
        "prospect_id": str(item.prospect_id),
        "memory_type": item.memory_type.value,
        "content": item.content,
        "context": item.context,
        "source_signal_id": str(item.source_signal_id) if item.source_signal_id else None,
        "mem0_id": item.mem0_id,
        "created_at": item.created_at.isoformat(),
    }
