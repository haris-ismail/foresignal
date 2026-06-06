import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class PlatformType(str, enum.Enum):
    reddit = "reddit"
    linkedin = "linkedin"
    hackernews = "hackernews"
    github = "github"


class EngagementContext(str, enum.Enum):
    post = "post"
    comment = "comment"


class SignalStatus(str, enum.Enum):
    new = "new"
    scored = "scored"
    queued = "queued"
    executed = "executed"
    ignored = "ignored"


class Signal(Base):
    __tablename__ = "signals"

    signal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    platform: Mapped[PlatformType] = mapped_column(
        Enum(PlatformType, name="platform_type", create_constraint=True),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    # content_embedding (vector(1536)) omitted: pgvector not installed in local dev PG
    url: Mapped[str] = mapped_column(Text, nullable=False)
    author_handle: Mapped[str] = mapped_column(String(255), nullable=False)
    author_role: Mapped[str | None] = mapped_column(String(255), nullable=True)
    company: Mapped[str | None] = mapped_column(String(255), nullable=True)
    engagement_context: Mapped[EngagementContext] = mapped_column(
        Enum(EngagementContext, name="engagement_context_type", create_constraint=True),
        nullable=False,
    )
    platform_metadata: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )
    source_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    ingestion_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    dedup_hash: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False
    )
    status: Mapped[SignalStatus] = mapped_column(
        Enum(SignalStatus, name="signal_status", create_constraint=True),
        nullable=False,
        default=SignalStatus.new,
        server_default="new",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    organization = relationship("Organization", backref="signals", lazy="selectin")

    def __repr__(self) -> str:
        return (
            f"<Signal(signal_id={self.signal_id}, platform='{self.platform}', "
            f"status='{self.status}')>"
        )
