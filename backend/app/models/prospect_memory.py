"""ProspectMemory: per-prospect long-term memory snapshots.

Backed by Mem0 when MEM0_API_KEY is configured; stored locally otherwise.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class MemoryType(str, enum.Enum):
    preference = "preference"
    objection = "objection"
    interest = "interest"
    context = "context"
    interaction = "interaction"
    competitive = "competitive"
    timing = "timing"


class ProspectMemory(Base):
    __tablename__ = "prospect_memory"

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
    memory_type: Mapped[MemoryType] = mapped_column(
        Enum(MemoryType, name="memory_type", create_constraint=True),
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    context: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    source_signal_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("signals.signal_id", ondelete="SET NULL"),
        nullable=True,
    )
    mem0_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    organization = relationship("Organization", lazy="selectin")
    prospect = relationship("Prospect", backref="memories", lazy="selectin")

    def __repr__(self) -> str:
        return f"<ProspectMemory(prospect={self.prospect_id}, type={self.memory_type})>"
