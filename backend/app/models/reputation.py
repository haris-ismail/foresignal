"""ReputationCapital: per-community karma / health for the outreach accounts we use.

Prevents burning accounts by enforcing cool-downs and minimum contribute-first
ratios before we let an agent DM or comment from a given handle.
"""
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.signal import PlatformType


class ReputationCapital(Base):
    __tablename__ = "reputation_capital"
    __table_args__ = (
        UniqueConstraint(
            "org_id", "platform", "community", "account_handle",
            name="uq_reputation_org_platform_community_handle",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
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
        Enum(PlatformType, name="platform_type", create_constraint=True, create_type=False),
        nullable=False,
    )
    community: Mapped[str] = mapped_column(String(255), nullable=False)
    account_handle: Mapped[str] = mapped_column(String(255), nullable=False)

    # Reputation metrics
    karma: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    helpful_posts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    outreach_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    outreach_replies: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    downvote_ratio: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0"
    )

    # Health and throttling
    health_score: Mapped[float] = mapped_column(
        Float, nullable=False, default=100.0, server_default="100"
    )
    cooldown_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    banned_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_engaged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    organization = relationship("Organization", backref="reputation_capital", lazy="selectin")

    def __repr__(self) -> str:
        return (
            f"<ReputationCapital(handle={self.account_handle}@{self.platform}, "
            f"community={self.community}, health={self.health_score})>"
        )
