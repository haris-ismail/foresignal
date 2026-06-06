"""Scoring service: calculates ICP match, authority, revenue potential, and composite scores."""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.signal import Signal
from app.models.signal_intelligence import SignalIntelligence
from app.models.signal_score import SignalScore
from app.models.organization import Organization
from app.services.intelligence_service import classify_content

logger = logging.getLogger(__name__)

# Default scoring weights
DEFAULT_WEIGHTS = {
    "icp_match": 0.25,
    "authority": 0.15,
    "intent": 0.30,
    "urgency": 0.15,
    "revenue": 0.15,
}

# Current model version
MODEL_VERSION = "foresignal-scoring-v1.0"


def calculate_icp_match(
    signal_content: str,
    platform_metadata: dict,
    icp_config: dict,
) -> float:
    """Calculate ICP match score (0-100) based on keyword matching against ICP parameters.

    Matches signal content and metadata against the organization's ICP configuration
    including industry, company stage, geography, and persona keywords.
    """
    if not icp_config:
        return 0.0

    content_lower = signal_content.lower()
    total_checks = 0
    total_matches = 0

    # Industry matching
    icp_industries = icp_config.get("industries", [])
    if icp_industries:
        total_checks += len(icp_industries)
        for industry in icp_industries:
            if industry.lower() in content_lower:
                total_matches += 1

    # Company stage matching
    icp_stages = icp_config.get("company_stages", [])
    if icp_stages:
        total_checks += len(icp_stages)
        for stage in icp_stages:
            if stage.lower() in content_lower:
                total_matches += 1

    # Geography matching
    icp_geos = icp_config.get("geographies", [])
    if icp_geos:
        total_checks += len(icp_geos)
        for geo in icp_geos:
            if geo.lower() in content_lower:
                total_matches += 1

    # Persona / role matching
    icp_personas = icp_config.get("personas", [])
    if icp_personas:
        total_checks += len(icp_personas)
        extracted_roles = platform_metadata.get("extracted_roles", [])
        roles_text = " ".join(extracted_roles).lower()
        for persona in icp_personas:
            persona_lower = persona.lower()
            if persona_lower in content_lower or persona_lower in roles_text:
                total_matches += 1

    # Company size matching
    icp_sizes = icp_config.get("company_sizes", [])
    if icp_sizes:
        total_checks += len(icp_sizes)
        estimated_size = platform_metadata.get("estimated_company_size", "")
        if estimated_size:
            for size in icp_sizes:
                if size.lower() == str(estimated_size).lower():
                    total_matches += 1

    # Keyword matching (custom keywords from ICP config)
    icp_keywords = icp_config.get("keywords", [])
    if icp_keywords:
        total_checks += len(icp_keywords)
        for keyword in icp_keywords:
            if keyword.lower() in content_lower:
                total_matches += 1

    # Technology stack matching
    icp_tech = icp_config.get("technologies", [])
    if icp_tech:
        total_checks += len(icp_tech)
        for tech in icp_tech:
            if tech.lower() in content_lower:
                total_matches += 1

    # Pain point matching
    icp_pain_points = icp_config.get("pain_points", [])
    if icp_pain_points:
        total_checks += len(icp_pain_points)
        for pain in icp_pain_points:
            if pain.lower() in content_lower:
                total_matches += 1

    if total_checks == 0:
        return 0.0

    # Normalize to 0-100, with a bonus for multiple matches
    base_score = (total_matches / total_checks) * 100
    # Bonus for high absolute match count (up to 20 extra points)
    match_bonus = min(20.0, total_matches * 5.0)
    raw_score = base_score + match_bonus

    return min(100.0, round(raw_score, 2))


def calculate_authority_score(platform_metadata: dict) -> float:
    """Calculate authority score (0-100) based on account metrics.

    Factors: account karma/score, post count, account age, verification status.
    """
    score = 0.0
    weight_total = 0.0

    # Karma / reputation score (max 40 points)
    karma = platform_metadata.get("author_karma")
    if karma is not None:
        try:
            karma = int(karma)
            if karma >= 50000:
                score += 40.0
            elif karma >= 10000:
                score += 32.0
            elif karma >= 5000:
                score += 24.0
            elif karma >= 1000:
                score += 16.0
            elif karma >= 100:
                score += 8.0
            else:
                score += 2.0
            weight_total += 40.0
        except (ValueError, TypeError):
            pass

    # Account age (max 25 points)
    account_age_days = platform_metadata.get("account_age_days")
    if account_age_days is not None:
        try:
            age = float(account_age_days)
            if age >= 1825:  # 5+ years
                score += 25.0
            elif age >= 1095:  # 3+ years
                score += 20.0
            elif age >= 365:  # 1+ year
                score += 15.0
            elif age >= 90:  # 3+ months
                score += 8.0
            elif age >= 30:  # 1+ month
                score += 4.0
            else:
                score += 1.0
            weight_total += 25.0
        except (ValueError, TypeError):
            pass

    # Post/comment activity (max 20 points)
    post_count = platform_metadata.get("post_count")
    comment_count = platform_metadata.get("comment_count")
    activity = 0
    if post_count is not None:
        try:
            activity += int(post_count)
        except (ValueError, TypeError):
            pass
    if comment_count is not None:
        try:
            activity += int(comment_count)
        except (ValueError, TypeError):
            pass

    if activity > 0:
        if activity >= 1000:
            score += 20.0
        elif activity >= 500:
            score += 16.0
        elif activity >= 100:
            score += 12.0
        elif activity >= 20:
            score += 6.0
        else:
            score += 2.0
        weight_total += 20.0

    # Verification status (max 15 points)
    is_verified = platform_metadata.get("is_verified", False)
    if is_verified:
        score += 15.0
    weight_total += 15.0

    # If we have no data at all, return a neutral score
    if weight_total == 0:
        return 30.0

    # Normalize based on available weights
    normalized = (score / weight_total) * 100.0
    return min(100.0, round(normalized, 2))


def calculate_revenue_potential(
    company_data: dict | None,
    icp_config: dict,
    intent_class: str | None,
    buying_stage: str | None,
) -> float:
    """Calculate revenue potential score (0-100) based on company signals and intent.

    Factors: company size, buying stage, intent class, budget signals.
    """
    if not company_data:
        company_data = {}

    score = 0.0

    # Company size factor (max 30 points)
    size_scores = {
        "enterprise": 30.0,
        "mid_market": 22.0,
        "smb": 14.0,
        "startup": 7.0,
    }
    estimated_size = company_data.get("estimated_company_size")
    if estimated_size:
        score += size_scores.get(estimated_size, 5.0)

    # Buying stage factor (max 30 points)
    stage_scores = {
        "decision": 30.0,
        "consideration": 22.0,
        "awareness": 12.0,
        "none": 2.0,
    }
    if buying_stage:
        score += stage_scores.get(buying_stage, 2.0)

    # Intent class factor (max 20 points)
    intent_scores = {
        "evaluating": 20.0,
        "comparing": 18.0,
        "planning": 14.0,
        "complaining": 10.0,
        "general": 4.0,
        "noise": 0.0,
    }
    if intent_class:
        score += intent_scores.get(intent_class, 0.0)

    # Budget signals factor (max 10 points)
    budget_signals = company_data.get("budget_signals")
    if budget_signals:
        if budget_signals.get("has_pricing_discussion"):
            score += 7.0
        if budget_signals.get("budget_mentions"):
            score += 3.0

    # Tech stack breadth factor (max 10 points) - more tools = bigger buyer
    tech_breadth = company_data.get("tech_stack_breadth", 0)
    if tech_breadth >= 5:
        score += 10.0
    elif tech_breadth >= 3:
        score += 6.0
    elif tech_breadth >= 1:
        score += 3.0

    return min(100.0, round(score, 2))


def calculate_composite_score(components: dict, weights: dict | None = None) -> float:
    """Calculate weighted composite score (0-100).

    Args:
        components: Dict with keys: icp_match, authority, intent, urgency, revenue.
                    Values should be in 0-100 range.
        weights: Optional custom weights. Defaults to DEFAULT_WEIGHTS.

    Returns:
        Weighted average score between 0-100.
    """
    w = weights or DEFAULT_WEIGHTS

    # Ensure all weights are present
    for key in DEFAULT_WEIGHTS:
        if key not in w:
            w[key] = DEFAULT_WEIGHTS[key]

    # Normalize weights to sum to 1.0
    total_weight = sum(w.values())
    if total_weight <= 0:
        w = DEFAULT_WEIGHTS
        total_weight = sum(w.values())

    composite = (
        components.get("icp_match", 0.0) * w["icp_match"]
        + components.get("authority", 0.0) * w["authority"]
        + components.get("intent", 0.0) * w["intent"]
        + components.get("urgency", 0.0) * w["urgency"]
        + components.get("revenue", 0.0) * w["revenue"]
    ) / total_weight

    return min(100.0, max(0.0, round(composite, 2)))


async def score_signal(
    db: AsyncSession,
    signal: Signal,
    org: Organization,
    llm_extraction: dict | None = None,
    intent_class: str | None = None,
    buying_stage: str | None = None,
    intent_probability: float = 0.0,
    urgency_weight: float = 0.2,
    company_data: dict | None = None,
) -> SignalScore:
    """Run all scoring calculations for a signal and persist the result.

    Args:
        db: Async database session.
        signal: The Signal being scored.
        org: The Organization owning this signal.
        llm_extraction: Raw LLM output from intent agent.
        intent_class: Classified intent type.
        buying_stage: Classified buying stage.
        intent_probability: LLM confidence as intent probability (0-1).
        urgency_weight: Normalized urgency weight (0-1).
        company_data: Enriched company data from research agent.

    Returns:
        Created SignalScore record.
    """
    icp_config = org.icp_config or {}
    scoring_config = org.scoring_config or {}
    custom_weights = scoring_config.get("weights")
    platform_metadata = signal.platform_metadata or {}

    # Calculate individual scores
    icp_match = calculate_icp_match(
        signal_content=signal.content,
        platform_metadata=platform_metadata,
        icp_config=icp_config,
    )

    authority = calculate_authority_score(platform_metadata)

    revenue = calculate_revenue_potential(
        company_data=company_data,
        icp_config=icp_config,
        intent_class=intent_class,
        buying_stage=buying_stage,
    )

    # Normalize intent and urgency to 0-100 scale for composite calculation
    intent_score_100 = intent_probability * 100.0
    urgency_score_100 = urgency_weight * 100.0

    # Build components dict for composite calculation
    components = {
        "icp_match": icp_match,
        "authority": authority,
        "intent": intent_score_100,
        "urgency": urgency_score_100,
        "revenue": revenue,
    }

    composite = calculate_composite_score(components, custom_weights)

    # Build immutable feature snapshot
    feature_snapshot = {
        "icp_match_score": icp_match,
        "authority_score": authority,
        "intent_probability": intent_probability,
        "urgency_weight": urgency_weight,
        "revenue_potential": revenue,
        "composite_score": composite,
        "components": components,
        "weights_used": custom_weights or DEFAULT_WEIGHTS,
        "icp_config_snapshot": icp_config,
        "platform_metadata_snapshot": platform_metadata,
        "signal_content_length": len(signal.content),
        "company_data": company_data,
        "intent_class": intent_class,
        "buying_stage": buying_stage,
        "scored_at": datetime.now(timezone.utc).isoformat(),
    }
    v2_intelligence = classify_content(signal.content, signal.url)
    if llm_extraction:
        v2_intelligence.update(
            {
                "buying_stage_v2": llm_extraction.get("buying_stage_v2")
                or v2_intelligence["buying_stage_v2"],
                "counter_signal_type": llm_extraction.get("counter_signal_type"),
                "hijack_opportunity": llm_extraction.get("hijack_opportunity")
                or v2_intelligence["hijack_opportunity"],
                "competitor_mentions": llm_extraction.get("competitive_mentions")
                or v2_intelligence["competitor_mentions"],
                "receipts": {"items": llm_extraction.get("receipts", [])}
                if llm_extraction.get("receipts")
                else v2_intelligence["receipts"],
                "suggested_citation": llm_extraction.get("suggested_citation")
                or v2_intelligence["suggested_citation"],
            }
        )
    explainability = {
        "summary": "Score is calculated from ICP fit, account authority, inferred intent, urgency, and revenue potential.",
        "receipts": v2_intelligence.get("receipts", {}).get("items", []),
        "components": components,
    }

    existing_score = await db.execute(
        select(SignalScore).where(
            SignalScore.signal_id == signal.signal_id,
            SignalScore.org_id == org.id,
        )
    )
    signal_score = existing_score.scalars().first()
    if signal_score is None:
        signal_score = SignalScore(
            signal_id=signal.signal_id,
            org_id=org.id,
            icp_match_score=icp_match,
            authority_score=authority,
            intent_probability=intent_probability,
            urgency_weight=urgency_weight,
            revenue_potential=revenue,
            composite_score=composite,
            feature_snapshot=feature_snapshot,
            llm_extraction=llm_extraction or {},
            explainability=explainability,
            model_version=MODEL_VERSION,
        )
        db.add(signal_score)
    else:
        signal_score.icp_match_score = icp_match
        signal_score.authority_score = authority
        signal_score.intent_probability = intent_probability
        signal_score.urgency_weight = urgency_weight
        signal_score.revenue_potential = revenue
        signal_score.composite_score = composite
        signal_score.feature_snapshot = feature_snapshot
        signal_score.llm_extraction = llm_extraction or {}
        signal_score.explainability = explainability
        signal_score.model_version = MODEL_VERSION

    existing_intelligence = await db.execute(
        select(SignalIntelligence).where(
            SignalIntelligence.signal_id == signal.signal_id,
            SignalIntelligence.org_id == org.id,
        )
    )
    intelligence = existing_intelligence.scalars().first()
    if intelligence is None:
        intelligence = SignalIntelligence(
            signal_id=signal.signal_id,
            org_id=org.id,
        )
        db.add(intelligence)
    intelligence.buying_stage_v2 = v2_intelligence["buying_stage_v2"]
    intelligence.counter_signal_type = v2_intelligence.get("counter_signal_type")
    intelligence.hijack_opportunity = v2_intelligence["hijack_opportunity"]
    intelligence.competitor_mentions = v2_intelligence.get("competitor_mentions", [])
    intelligence.ecosystem_mentions = v2_intelligence.get("ecosystem_mentions", [])
    intelligence.pre_visit = v2_intelligence.get("pre_visit", True)
    intelligence.receipts = v2_intelligence.get("receipts")
    intelligence.suggested_citation = v2_intelligence.get("suggested_citation")
    intelligence.model_version = "intelligence-v1"
    await db.flush()

    logger.info(
        "Scored signal %s: composite=%.2f (icp=%.2f, auth=%.2f, intent=%.2f, urg=%.2f, rev=%.2f)",
        signal.signal_id,
        composite,
        icp_match,
        authority,
        intent_score_100,
        urgency_score_100,
        revenue,
    )

    return signal_score


async def get_score_for_signal(
    db: AsyncSession,
    signal_id: uuid.UUID,
    org_id: uuid.UUID,
) -> SignalScore | None:
    """Retrieve an existing score for a signal."""
    result = await db.execute(
        select(SignalScore).where(
            SignalScore.signal_id == signal_id,
            SignalScore.org_id == org_id,
        )
    )
    return result.scalars().first()


async def update_org_scoring_config(
    db: AsyncSession,
    org_id: uuid.UUID,
    scoring_config: dict,
) -> Organization:
    """Update an organization's scoring configuration (weights, thresholds, etc.)."""
    result = await db.execute(
        select(Organization).where(Organization.id == org_id)
    )
    org = result.scalars().first()
    if org is None:
        raise ValueError(f"Organization {org_id} not found")

    # Validate weights if provided
    weights = scoring_config.get("weights")
    if weights:
        required_keys = {"icp_match", "authority", "intent", "urgency", "revenue"}
        provided_keys = set(weights.keys())
        if not required_keys.issubset(provided_keys):
            missing = required_keys - provided_keys
            raise ValueError(f"Missing weight keys: {missing}")

        # Ensure all weights are positive numbers
        for key, value in weights.items():
            if not isinstance(value, (int, float)) or value < 0:
                raise ValueError(f"Weight '{key}' must be a non-negative number, got {value}")

    # Merge with existing config
    existing_config = org.scoring_config or {}
    existing_config.update(scoring_config)
    org.scoring_config = existing_config

    await db.flush()
    return org
