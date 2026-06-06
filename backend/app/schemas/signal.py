import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


# ── Response Schemas ─────────────────────────────────────────


class SignalScoreResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    signal_id: uuid.UUID
    overall_score: float
    icp_match_score: float
    authority_score: float
    intent_score: float
    urgency_score: float
    revenue_potential_score: float
    intent_class: str | None = None
    pain_point: str | None = None
    buying_stage: str | None = None
    competitive_mentions: list[str] | None = None
    scored_at: datetime | None = None


class EngagementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    signal_id: uuid.UUID
    action_type: str
    content: str | None = None
    performed_by: uuid.UUID | None = None
    performed_at: datetime | None = None


class SignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    signal_id: uuid.UUID
    org_id: uuid.UUID
    platform: str
    content: str
    url: str
    author_handle: str
    author_role: str | None = None
    company: str | None = None
    engagement_context: str
    platform_metadata: dict
    source_timestamp: datetime
    ingestion_timestamp: datetime
    dedup_hash: str
    status: str
    created_at: datetime


class SignalDetailResponse(SignalResponse):
    score: SignalScoreResponse | None = None
    engagements: list[EngagementResponse] = []


# ── Request / Filter Schemas ─────────────────────────────────


class SignalListParams(BaseModel):
    platform: str | None = None
    status: str | None = None
    intent_class: str | None = None
    min_score: float | None = None
    max_score: float | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    search: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)


class SignalStatsResponse(BaseModel):
    total: int
    by_status: dict[str, int]
    by_platform: dict[str, int]
    high_score_count: int


class ManualIngestRequest(BaseModel):
    """Trigger an ad-hoc ingestion. Any field left None falls back to the
    organization's icp_config defaults. `sources` selects which fetchers run."""

    platform: str | None = None
    sources: list[str] | None = None
    subreddits: list[str] | None = None
    keywords: list[str] | None = None
    hn_feeds: list[str] | None = None
    github_repos: list[str] | None = None
    limit: int = Field(default=50, ge=1, le=500)
