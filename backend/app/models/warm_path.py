"""WarmPath: cached Neo4j path between a target prospect and our network.

Recomputed periodically when Neo4j is configured; empty otherwise
(frontend surfaces a "Coming Soon" banner).
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Integer, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class WarmPath(Base):
    __tablename__ = "warm_paths"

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
    prospect_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("prospects.id", ondelete="CASCADE"),
        nullable=False,
    )

    path_nodes: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    path_edges: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    path_length: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    strength_score: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0, server_default="0"
    )
    last_computed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    organization = relationship("Organization", lazy="selectin")
    prospect = relationship("Prospect", backref="warm_paths", lazy="selectin")

    def __repr__(self) -> str:
        return (
            f"<WarmPath(prospect={self.prospect_id}, len={self.path_length}, "
            f"strength={self.strength_score})>"
        )
