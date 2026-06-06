import hashlib
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.prospect import Prospect
from app.models.signal import EngagementContext, PlatformType, Signal, SignalStatus
from app.schemas.signal import SignalListParams


def _compute_dedup_hash(platform: str, url: str) -> str:
    """Compute a SHA-256 hex digest for deduplication based on platform + url."""
    raw = f"{platform}:{url}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


async def ingest_signal(
    db: AsyncSession,
    org_id: uuid.UUID,
    raw_signal: dict,
) -> Signal:
    """Ingest a single raw signal dict into the database.

    Computes dedup_hash and skips if a signal with the same hash already exists.
    Returns the Signal (existing or newly created).
    """
    platform = raw_signal["platform"]
    url = raw_signal["url"]
    dedup_hash = _compute_dedup_hash(platform, url)

    # Check for existing signal with the same hash
    result = await db.execute(
        select(Signal).where(Signal.dedup_hash == dedup_hash)
    )
    existing = result.scalars().first()
    if existing is not None:
        return existing

    # Parse source timestamp from UTC float
    source_ts_utc = raw_signal.get("source_timestamp_utc")
    if isinstance(source_ts_utc, (int, float)):
        source_timestamp = datetime.fromtimestamp(source_ts_utc, tz=timezone.utc)
    elif isinstance(source_ts_utc, datetime):
        source_timestamp = source_ts_utc
    else:
        source_timestamp = datetime.now(timezone.utc)

    now = datetime.now(timezone.utc)

    signal = Signal(
        org_id=org_id,
        platform=PlatformType(platform),
        content=raw_signal["content"],
        url=url,
        author_handle=raw_signal["author_handle"],
        author_role=raw_signal.get("author_role"),
        company=raw_signal.get("company"),
        engagement_context=EngagementContext(raw_signal["engagement_context"]),
        platform_metadata=raw_signal.get("platform_metadata", {}),
        source_timestamp=source_timestamp,
        ingestion_timestamp=now,
        dedup_hash=dedup_hash,
        status=SignalStatus.new,
    )
    db.add(signal)
    await db.flush()
    await db.refresh(signal)

    # Bump the org's monthly usage counter so plan limits / billing can read it.
    # Reset is owned by app.tasks.engagement_tasks.reset_monthly_signal_counts.
    from app.models.organization import Organization
    await db.execute(
        Organization.__table__.update()
        .where(Organization.id == org_id)
        .values(signal_count_month=Organization.signal_count_month + 1)
    )

    # Upsert a Prospect row so downstream services (Neo4j sync, warm-path
    # queries, prospect memory) have something to attach to. Without this the
    # only Prospect rows in the DB come from the demo seed and live HN/GitHub
    # signals end up orphaned.
    deterministic_prospect_id = uuid.uuid5(
        uuid.NAMESPACE_DNS,
        f"foresignal-prospect:{org_id}:{platform}:{raw_signal['author_handle']}",
    )
    display = (raw_signal["author_handle"] or "").replace("-", " ").replace("_", " ").title()
    await db.execute(
        pg_insert(Prospect)
        .values(
            id=deterministic_prospect_id,
            org_id=org_id,
            author_handle=raw_signal["author_handle"],
            platform=PlatformType(platform),
            display_name=display or raw_signal["author_handle"],
            company=raw_signal.get("company"),
            role_title=raw_signal.get("author_role"),
            last_seen_at=source_timestamp,
        )
        .on_conflict_do_update(
            index_elements=["id"],
            set_={
                "last_seen_at": source_timestamp,
                "company": raw_signal.get("company"),
                "role_title": raw_signal.get("author_role"),
            },
        )
    )

    return signal


async def get_signals(
    db: AsyncSession,
    org_id: uuid.UUID,
    filters: SignalListParams,
) -> tuple[list[Signal], int]:
    """Fetch filtered, paginated signals for an organization.

    Returns (signals, total_count).
    """
    base_query = select(Signal).where(Signal.org_id == org_id)

    # Apply filters
    if filters.platform:
        base_query = base_query.where(Signal.platform == PlatformType(filters.platform))
    if filters.status:
        base_query = base_query.where(Signal.status == SignalStatus(filters.status))
    if filters.date_from:
        base_query = base_query.where(Signal.created_at >= filters.date_from)
    if filters.date_to:
        base_query = base_query.where(Signal.created_at <= filters.date_to)
    if filters.search:
        base_query = base_query.where(Signal.content.ilike(f"%{filters.search}%"))

    # Count total
    count_query = select(func.count()).select_from(base_query.subquery())
    total_result = await db.execute(count_query)
    total_count = total_result.scalar_one()

    # Apply ordering and pagination
    offset = (filters.page - 1) * filters.page_size
    signals_query = (
        base_query
        .order_by(Signal.created_at.desc())
        .offset(offset)
        .limit(filters.page_size)
    )
    result = await db.execute(signals_query)
    signals = list(result.scalars().all())

    return signals, total_count


async def get_signal_by_id(
    db: AsyncSession,
    org_id: uuid.UUID,
    signal_id: uuid.UUID,
) -> Signal | None:
    """Fetch a single signal by ID, scoped to an organization."""
    result = await db.execute(
        select(Signal).where(
            Signal.signal_id == signal_id,
            Signal.org_id == org_id,
        )
    )
    return result.scalars().first()


async def update_signal_status(
    db: AsyncSession,
    signal_id: uuid.UUID,
    org_id: uuid.UUID,
    status: SignalStatus,
) -> Signal | None:
    """Update the status of a signal. Returns the updated signal or None."""
    result = await db.execute(
        select(Signal).where(
            Signal.signal_id == signal_id,
            Signal.org_id == org_id,
        )
    )
    signal = result.scalars().first()
    if signal is None:
        return None

    signal.status = status
    db.add(signal)
    await db.flush()
    await db.refresh(signal)
    return signal


async def get_signal_stats(
    db: AsyncSession,
    org_id: uuid.UUID,
) -> dict:
    """Get aggregated signal statistics for an organization."""
    # Total count
    total_result = await db.execute(
        select(func.count())
        .select_from(Signal)
        .where(Signal.org_id == org_id)
    )
    total = total_result.scalar_one()

    # By status
    status_result = await db.execute(
        select(Signal.status, func.count())
        .where(Signal.org_id == org_id)
        .group_by(Signal.status)
    )
    by_status = {row[0].value: row[1] for row in status_result.all()}

    # By platform
    platform_result = await db.execute(
        select(Signal.platform, func.count())
        .where(Signal.org_id == org_id)
        .group_by(Signal.platform)
    )
    by_platform = {row[0].value: row[1] for row in platform_result.all()}

    # High score count - signals that have been scored (status beyond "new")
    high_score_result = await db.execute(
        select(func.count())
        .select_from(Signal)
        .where(
            Signal.org_id == org_id,
            Signal.status == SignalStatus.scored,
        )
    )
    high_score_count = high_score_result.scalar_one()

    return {
        "total": total,
        "by_status": by_status,
        "by_platform": by_platform,
        "high_score_count": high_score_count,
    }
