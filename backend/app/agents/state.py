from typing import Optional, TypedDict


class ForesignalState(TypedDict):
    signal_id: str
    org_id: str
    signal_content: str
    platform: str
    platform_metadata: dict
    author_handle: str
    icp_config: dict
    scoring_config: dict
    # Research outputs
    prospect_data: Optional[dict]
    company_data: Optional[dict]
    # Intent outputs
    intent_class: Optional[str]
    buying_stage: Optional[str]
    pain_point: Optional[str]
    urgency: Optional[int]
    confidence: Optional[float]
    llm_extraction: Optional[dict]
    buying_stage_v2: Optional[str]
    counter_signal_type: Optional[str]
    hijack_opportunity: Optional[str]
    receipts: Optional[list[dict]]
    suggested_citation: Optional[str]
    # Scoring outputs
    icp_match_score: Optional[float]
    authority_score: Optional[float]
    intent_probability: Optional[float]
    urgency_weight: Optional[float]
    revenue_potential: Optional[float]
    composite_score: Optional[float]
    feature_snapshot: Optional[dict]
    # Strategy outputs
    engagement_decision: Optional[str]
    recommended_angle: Optional[str]
    timing_delay_hours: Optional[int]
    # Message outputs
    generated_message: Optional[str]
    message_quality_score: Optional[float]
    message_guardrail: Optional[dict]
    # Errors
    errors: list[str]
    retry_count: int
