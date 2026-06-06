import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Dashboard KPI Metrics ────────────────────────────────────


class DashboardMetricsResponse(BaseModel):
    total_signals_today: int = 0
    total_signals_week: int = 0
    high_score_signals_count: int = 0
    pending_approvals_count: int = 0
    engagement_sent_week: int = 0
    reply_rate: float = 0.0
    meeting_rate: float = 0.0
    pipeline_influenced: Decimal = Decimal("0.00")
    revenue_attributed: Decimal = Decimal("0.00")


# ── Funnel ───────────────────────────────────────────────────


class FunnelStageResponse(BaseModel):
    stage: str
    count: int
    conversion_rate: float


# ── Platform Breakdown ───────────────────────────────────────


class PlatformBreakdownResponse(BaseModel):
    platform: str
    signals: int
    engagements: int
    meetings: int
    revenue: float


# ── Score Distribution ───────────────────────────────────────


class ScoreDistributionResponse(BaseModel):
    bucket: str
    count: int


# ── Revenue by Signal Type ───────────────────────────────────


class RevenueByTypeResponse(BaseModel):
    intent_class: str
    signals: int
    revenue: float
    avg_deal_size: float


# ── Outcome Create / Response ────────────────────────────────


class OutcomeCreateRequest(BaseModel):
    signal_id: uuid.UUID
    engagement_id: Optional[uuid.UUID] = None
    meeting_scheduled: bool = False
    meeting_at: Optional[datetime] = None
    opportunity_value: Optional[Decimal] = None
    closed_status: Optional[str] = None
    crm_platform: Optional[str] = None


class OutcomeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    outcome_id: uuid.UUID
    signal_id: uuid.UUID
    engagement_id: Optional[uuid.UUID] = None
    org_id: uuid.UUID
    crm_opportunity_id: Optional[str] = None
    crm_contact_id: Optional[str] = None
    crm_platform: Optional[str] = None
    meeting_scheduled: bool = False
    meeting_at: Optional[datetime] = None
    opportunity_created: bool = False
    opportunity_value: Optional[Decimal] = None
    closed_status: Optional[str] = None
    close_date: Optional[date] = None
    revenue_amount: Optional[Decimal] = None
    recorded_at: datetime


# ── Date Range Params ────────────────────────────────────────


class ModelPerformanceResponse(BaseModel):
    total_high_score_signals: int = 0
    meetings_from_high_score: int = 0
    revenue_from_high_score: int = 0
    total_outcomes: int = 0
    meeting_accuracy: float = 0.0
    revenue_accuracy: float = 0.0
    learning_active: bool = False


class DateRangeParams(BaseModel):
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    days: int = Field(default=30, ge=1, le=365)
