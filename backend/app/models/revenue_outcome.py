import enum
import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Numeric,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class CRMPlatform(str, enum.Enum):
    salesforce = "salesforce"
    hubspot = "hubspot"


class ClosedStatus(str, enum.Enum):
    open = "open"
    won = "won"
    lost = "lost"


class RevenueOutcome(Base):
    __tablename__ = "revenue_outcomes"

    outcome_id: Mapped[uuid.UUID] = mapped_column(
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
    engagement_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("engagements.engagement_id", ondelete="SET NULL"),
        nullable=True,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )
    crm_opportunity_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    crm_contact_id: Mapped[str | None] = mapped_column(
        String(255), nullable=True
    )
    crm_platform: Mapped[CRMPlatform | None] = mapped_column(
        Enum(CRMPlatform, name="crm_platform_type", create_constraint=True),
        nullable=True,
    )
    meeting_scheduled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    meeting_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    opportunity_created: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    opportunity_value: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    closed_status: Mapped[ClosedStatus | None] = mapped_column(
        Enum(ClosedStatus, name="closed_status_type", create_constraint=True),
        nullable=True,
    )
    close_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    revenue_amount: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    signal = relationship("Signal", backref="revenue_outcomes", lazy="selectin")
    engagement = relationship(
        "Engagement", backref="revenue_outcomes", lazy="selectin"
    )
    organization = relationship(
        "Organization", backref="revenue_outcomes", lazy="selectin"
    )

    def __repr__(self) -> str:
        return (
            f"<RevenueOutcome(outcome_id={self.outcome_id}, "
            f"signal_id={self.signal_id}, closed_status='{self.closed_status}')>"
        )
