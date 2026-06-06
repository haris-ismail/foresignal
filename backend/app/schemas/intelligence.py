from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.prospect_memory import MemoryType


class IntelligenceSignalCard(BaseModel):
    signal_id: str
    platform: str
    author_handle: str
    company: str | None = None
    content: str
    url: str
    score: float | None = None
    buying_stage_v2: str
    counter_signal_type: str | None = None
    hijack_opportunity: str
    competitor_mentions: list[str] = Field(default_factory=list)
    receipts: dict[str, Any] | None = None
    suggested_citation: str | None = None


class IntelligenceSummary(BaseModel):
    signals_analyzed: int
    pre_visit_count: int
    counter_signal_count: int
    hijack_opportunity_count: int
    configured_integrations: int


class IntelligenceOverviewResponse(BaseModel):
    generated_at: str
    summary: IntelligenceSummary
    buying_stage_breakdown: list[dict[str, Any]]
    competitor_mentions: list[dict[str, Any]]
    pre_visit_feed: list[IntelligenceSignalCard]
    counter_signals: list[IntelligenceSignalCard]
    hijack_opportunities: list[IntelligenceSignalCard]


class SignalReceiptsResponse(BaseModel):
    items: list[IntelligenceSignalCard]


class HeatmapResponse(BaseModel):
    items: list[dict[str, Any]]


class IntegrationStatusResponse(BaseModel):
    key: str
    name: str
    description: str
    features: list[str]
    required_env: list[str]
    configured: bool
    coming_soon_message: str | None = None


class IntegrationStatusListResponse(BaseModel):
    integrations: list[IntegrationStatusResponse]
    summary: dict[str, Any]


class PublicAuthProvidersResponse(BaseModel):
    google: bool


class PlaybookResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    enabled: bool
    trigger_type: str
    trigger_config: dict[str, Any]
    action_sequence: list[dict[str, Any]]
    max_runs_per_day: int
    require_human_approval: bool
    stats: dict[str, Any]


class PlaybookListResponse(BaseModel):
    items: list[PlaybookResponse]


class PlaybookRunResponse(BaseModel):
    id: str
    playbook_id: str
    signal_id: str | None = None
    state: str
    current_step: int
    execution_log: list[dict[str, Any]]
    workflow_id: str | None = None
    started_at: str | None = None
    completed_at: str | None = None


class PlaybookRunListResponse(BaseModel):
    items: list[PlaybookRunResponse]


class NetworkProspectResponse(BaseModel):
    id: str
    author_handle: str
    platform: str
    display_name: str | None = None
    company: str | None = None
    role_title: str | None = None
    last_seen_at: str | None = None


class WarmPathResponse(BaseModel):
    id: str
    prospect_id: str
    path_nodes: list[Any]
    path_edges: list[Any]
    path_length: int
    strength_score: float
    last_computed_at: str


class GraphStatsResponse(BaseModel):
    prospects: int
    edges: int
    customers: int
    communities: int


class LiveWarmPathResponse(BaseModel):
    prospect_id: str | None = None
    target_handle: str | None = None
    bridge_handle: str | None = None
    bridge_id: str | None = None
    strength_score: float
    source: str = "neo4j"


class NetworkOverviewResponse(BaseModel):
    neo4j_configured: bool
    graph_stats: GraphStatsResponse | None = None
    prospects: list[NetworkProspectResponse]
    warm_paths: list[WarmPathResponse]
    live_warm_paths: list[LiveWarmPathResponse] = []
    coming_soon: str | None = None


class MemoryCreateRequest(BaseModel):
    memory_type: MemoryType = MemoryType.context
    content: str = Field(min_length=3, max_length=4000)
    context: dict[str, Any] | None = None


class ProspectMemoryItemResponse(BaseModel):
    id: str
    prospect_id: str
    memory_type: str
    content: str
    context: dict[str, Any] | None = None
    source_signal_id: str | None = None
    mem0_id: str | None = None
    created_at: str


class ProspectMemoryResponse(BaseModel):
    mem0_configured: bool
    items: list[ProspectMemoryItemResponse]
    remote_items: list[dict[str, Any]]
    query_used: str | None = None
    coming_soon: str | None = None


class MemoryCreatedResponse(BaseModel):
    id: str
    prospect_id: str
    memory_type: str
    content: str
    context: dict[str, Any] | None = None
    mem0_id: str | None = None
    created_at: str


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

