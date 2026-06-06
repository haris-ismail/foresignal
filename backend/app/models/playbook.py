"""Playbook: trigger-driven automation recipe.

A playbook listens for signals matching a trigger (e.g. competitor mention,
counter-signal, hot intent) and runs an ordered action sequence (comment,
wait, dm, offer-meeting, update-crm).

Runs are recorded in PlaybookRun for observability.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class PlaybookTriggerType(str, enum.Enum):
    intent_threshold = "intent_threshold"
    competitor_hijack = "competitor_hijack"
    counter_signal = "counter_signal"
    buying_stage = "buying_stage"
    keyword_match = "keyword_match"
    composite = "composite"


class PlaybookRunState(str, enum.Enum):
    pending = "pending"
    running = "running"
    waiting = "waiting"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class Playbook(Base):
    __tablename__ = "playbooks"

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
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    trigger_type: Mapped[PlaybookTriggerType] = mapped_column(
        Enum(PlaybookTriggerType, name="playbook_trigger_type", create_constraint=True),
        nullable=False,
    )
    trigger_config: Mapped[dict] = mapped_column(
        JSONB, nullable=False, server_default="{}"
    )
    action_sequence: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )

    # Guardrails
    max_runs_per_day: Mapped[int] = mapped_column(
        Integer, nullable=False, default=50, server_default="50"
    )
    require_human_approval: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # Stats
    total_runs: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    successful_runs: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    meetings_booked: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    revenue_influenced: Mapped[float] = mapped_column(
        nullable=False, default=0.0, server_default="0"
    )

    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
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

    organization = relationship("Organization", backref="playbooks", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Playbook(id={self.id}, name='{self.name}', trigger={self.trigger_type})>"


class PlaybookRun(Base):
    __tablename__ = "playbook_runs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    playbook_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("playbooks.id", ondelete="CASCADE"),
        nullable=False,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    signal_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("signals.signal_id", ondelete="SET NULL"),
        nullable=True,
    )
    state: Mapped[PlaybookRunState] = mapped_column(
        Enum(PlaybookRunState, name="playbook_run_state", create_constraint=True),
        nullable=False,
        default=PlaybookRunState.pending,
        server_default="pending",
    )
    current_step: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    execution_log: Mapped[list] = mapped_column(
        JSONB, nullable=False, server_default="[]"
    )
    workflow_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    playbook = relationship("Playbook", backref="runs", lazy="selectin")

    def __repr__(self) -> str:
        return (
            f"<PlaybookRun(id={self.id}, playbook_id={self.playbook_id}, "
            f"state={self.state})>"
        )
