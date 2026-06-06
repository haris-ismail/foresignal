import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Response Schemas ─────────────────────────────────────────


class EngagementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    engagement_id: uuid.UUID
    signal_id: uuid.UUID
    org_id: uuid.UUID
    assigned_to: uuid.UUID | None = None
    action_type: str
    state: str
    content_generated: str | None = None
    content_final: str | None = None
    guardrail_snapshot: dict | None = None
    approved_by: uuid.UUID | None = None
    approved_at: datetime | None = None
    sent_at: datetime | None = None
    delivery_status: str | None = None
    reply_received: bool = False
    reply_at: datetime | None = None
    escalation_count: int = 0
    created_at: datetime

    # Enriched fields from related signal
    signal_content: str | None = None
    signal_platform: str | None = None
    signal_author_handle: str | None = None
    signal_url: str | None = None
    signal_score: float | None = None


class EngagementStatsResponse(BaseModel):
    total: int
    by_state: dict[str, int]
    by_action_type: dict[str, int]
    sent_today: int = 0
    reply_rate: float = 0.0


# ── Request / Filter Schemas ────────────────────────────────


class EngagementListParams(BaseModel):
    state: str | None = None
    action_type: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class EngagementCreateRequest(BaseModel):
    signal_id: uuid.UUID


class EngagementApproveRequest(BaseModel):
    content_final: str | None = None


class EngagementRejectRequest(BaseModel):
    reason: str | None = None
