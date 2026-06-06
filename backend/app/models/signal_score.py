import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, backref, mapped_column, relationship

from app.core.database import Base


class SignalScore(Base):
    __tablename__ = "signal_scores"

    score_id: Mapped[uuid.UUID] = mapped_column(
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
    icp_match_score: Mapped[float] = mapped_column(Float, nullable=False)
    authority_score: Mapped[float] = mapped_column(Float, nullable=False)
    intent_probability: Mapped[float] = mapped_column(Float, nullable=False)
    urgency_weight: Mapped[float] = mapped_column(Float, nullable=False)
    revenue_potential: Mapped[float] = mapped_column(Float, nullable=False)
    composite_score: Mapped[float] = mapped_column(Float, nullable=False)
    feature_snapshot: Mapped[dict] = mapped_column(JSONB, nullable=False)
    llm_extraction: Mapped[dict] = mapped_column(JSONB, nullable=False)
    explainability: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    model_version: Mapped[str] = mapped_column(String(50), nullable=False)
    scored_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    signal = relationship(
        "Signal",
        backref=backref("score", uselist=False),
        lazy="selectin",
        uselist=False,
    )
    organization = relationship("Organization", backref="signal_scores", lazy="selectin")

    def __repr__(self) -> str:
        return (
            f"<SignalScore(score_id={self.score_id}, signal_id={self.signal_id}, "
            f"composite_score={self.composite_score})>"
        )
