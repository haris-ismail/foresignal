"""SignalIntelligence: extended classification attached 1:1 to each Signal.

Keeps the original Signal table stable while capturing the novel fields:
- Finer-grained buying-journey stage
- Counter-signal type (already-bought / churned / rejected-us)
- Competitor mentions and hijack opportunity type
- Pre-visit flag + first-visit timestamp (detect-before-visit lead time)
- Structured explainability "receipts"
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.core.database import Base


class BuyingStage(str, enum.Enum):
    problem_aware = "problem_aware"
    solution_aware = "solution_aware"
    vendor_evaluating = "vendor_evaluating"
    in_poc = "in_poc"
    post_purchase = "post_purchase"
    regret = "regret"
    none = "none"


class CounterSignalType(str, enum.Enum):
    already_purchased_competitor = "already_purchased_competitor"
    already_purchased_us = "already_purchased_us"
    rejected_us = "rejected_us"
    churned_from_competitor = "churned_from_competitor"
    churned_from_us = "churned_from_us"
    burned_by_outreach = "burned_by_outreach"
    out_of_icp = "out_of_icp"


class HijackOpportunity(str, enum.Enum):
    competitor_alternatives_ask = "competitor_alternatives_ask"
    competitor_complaint = "competitor_complaint"
    stack_replacement = "stack_replacement"
    feature_gap = "feature_gap"
    none = "none"


class SignalIntelligence(Base):
    __tablename__ = "signal_intelligence"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    signal_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("signals.signal_id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Enhanced classification
    buying_stage_v2: Mapped[BuyingStage] = mapped_column(
        Enum(BuyingStage, name="buying_stage_v2", create_constraint=True),
        nullable=False,
        default=BuyingStage.none,
        server_default="none",
    )
    counter_signal_type: Mapped[CounterSignalType | None] = mapped_column(
        Enum(CounterSignalType, name="counter_signal_type", create_constraint=True),
        nullable=True,
    )
    hijack_opportunity: Mapped[HijackOpportunity] = mapped_column(
        Enum(HijackOpportunity, name="hijack_opportunity", create_constraint=True),
        nullable=False,
        default=HijackOpportunity.none,
        server_default="none",
    )

    # Competitive intel
    competitor_mentions: Mapped[list | None] = mapped_column(JSONB, nullable=True)
    ecosystem_mentions: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    # Pre-visit detection
    pre_visit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    first_visit_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Structured receipts: list of {feature, contribution, evidence_quote, evidence_url, confidence}
    receipts: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    # Quote snippet used for cite-the-post guardrail
    suggested_citation: Mapped[str | None] = mapped_column(String(1024), nullable=True)

    model_version: Mapped[str] = mapped_column(
        String(50), nullable=False, default="intelligence-v1"
    )
    extracted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    signal = relationship(
        "Signal",
        backref=backref("intelligence", uselist=False),
        lazy="selectin",
    )

    def __repr__(self) -> str:
        return (
            f"<SignalIntelligence(id={self.id}, stage={self.buying_stage_v2}, "
            f"counter={self.counter_signal_type})>"
        )
