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


class ActionType(str, enum.Enum):
    comment = "comment"
    dm = "dm"
    ignore = "ignore"


class EngagementState(str, enum.Enum):
    detected = "detected"
    scored = "scored"
    queued = "queued"
    approved = "approved"
    rejected = "rejected"
    sent = "sent"
    awaiting_reply = "awaiting_reply"
    escalated = "escalated"
    done = "done"


class Engagement(Base):
    __tablename__ = "engagements"

    engagement_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    signal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("signals.signal_id", ondelete="CASCADE"),
        nullable=False,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action_type: Mapped[ActionType] = mapped_column(
        Enum(ActionType, name="action_type", create_constraint=True),
        nullable=False,
    )
    state: Mapped[EngagementState] = mapped_column(
        Enum(EngagementState, name="engagement_state", create_constraint=True),
        nullable=False,
        default=EngagementState.detected,
        server_default="detected",
    )
    content_generated: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_final: Mapped[str | None] = mapped_column(Text, nullable=True)
    guardrail_snapshot: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    delivery_status: Mapped[str | None] = mapped_column(
        String(50), nullable=True
    )
    reply_received: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    reply_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    escalation_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationships
    signal = relationship("Signal", backref="engagements", lazy="selectin")
    organization = relationship(
        "Organization", backref="engagements", lazy="selectin"
    )
    assignee = relationship(
        "User",
        foreign_keys=[assigned_to],
        backref="assigned_engagements",
        lazy="selectin",
    )
    approver = relationship(
        "User",
        foreign_keys=[approved_by],
        backref="approved_engagements",
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<Engagement(engagement_id={self.engagement_id}, "
            f"state='{self.state}', action_type='{self.action_type}')>"
        )
