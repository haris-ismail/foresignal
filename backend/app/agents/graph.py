"""LangGraph agent graph: orchestrates the full signal processing pipeline."""

import logging

from langgraph.graph import END, StateGraph

from app.agents.intent_agent import intent_node
from app.agents.research_agent import research_node
from app.agents.signal_agent import signal_node
from app.agents.state import ForesignalState
from app.services.scoring_service import (
    calculate_authority_score,
    calculate_composite_score,
    calculate_icp_match,
    calculate_revenue_potential,
)

logger = logging.getLogger(__name__)


async def _research_node(state: ForesignalState) -> dict:
    """Wrapper for research node with error handling."""
    try:
        return await research_node(state)
    except Exception as e:
        logger.exception("Research node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"research_node: {str(e)}")
        return {"prospect_data": {}, "company_data": {}, "errors": errors}


async def _signal_node(state: ForesignalState) -> dict:
    """Wrapper for signal preprocessing node with error handling."""
    try:
        return signal_node(state)
    except Exception as e:
        logger.exception("Signal node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"signal_node: {str(e)}")
        return {"errors": errors}


async def _intent_node(state: ForesignalState) -> dict:
    """Wrapper for intent classification node with error handling."""
    try:
        return await intent_node(state)
    except Exception as e:
        logger.exception("Intent node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"intent_node: {str(e)}")
        return {
            "intent_class": "noise",
            "buying_stage": "none",
            "intent_probability": 0.0,
            "urgency_weight": 0.2,
            "engagement_decision": "ignore",
            "llm_extraction": {"error": str(e)},
            "errors": errors,
        }


async def scoring_node(state: ForesignalState) -> dict:
    """Scoring node: calculates all component scores and composite score.

    Uses the scoring service functions to compute ICP match, authority,
    revenue potential, and composite scores from state data.
    """
    try:
        signal_content = state.get("signal_content", "")
        platform_metadata = state.get("platform_metadata", {})
        icp_config = state.get("icp_config", {})
        scoring_config = state.get("scoring_config", {})
        company_data = state.get("company_data")
        intent_class = state.get("intent_class")
        buying_stage = state.get("buying_stage")
        intent_probability = state.get("intent_probability", 0.0)
        urgency_weight = state.get("urgency_weight", 0.2)

        # Calculate individual scores
        icp_match = calculate_icp_match(signal_content, platform_metadata, icp_config)
        authority = calculate_authority_score(platform_metadata)
        revenue = calculate_revenue_potential(
            company_data=company_data,
            icp_config=icp_config,
            intent_class=intent_class,
            buying_stage=buying_stage,
        )

        # Normalize to 0-100 for composite
        intent_score_100 = intent_probability * 100.0
        urgency_score_100 = urgency_weight * 100.0

        components = {
            "icp_match": icp_match,
            "authority": authority,
            "intent": intent_score_100,
            "urgency": urgency_score_100,
            "revenue": revenue,
        }

        custom_weights = scoring_config.get("weights")
        composite = calculate_composite_score(components, custom_weights)

        # Build feature snapshot
        feature_snapshot = {
            "icp_match_score": icp_match,
            "authority_score": authority,
            "intent_probability": intent_probability,
            "urgency_weight": urgency_weight,
            "revenue_potential": revenue,
            "composite_score": composite,
            "components": components,
            "weights_used": custom_weights or {
                "icp_match": 0.25,
                "authority": 0.15,
                "intent": 0.30,
                "urgency": 0.15,
                "revenue": 0.15,
            },
        }

        return {
            "icp_match_score": icp_match,
            "authority_score": authority,
            "intent_probability": intent_probability,
            "urgency_weight": urgency_weight,
            "revenue_potential": revenue,
            "composite_score": composite,
            "feature_snapshot": feature_snapshot,
        }

    except Exception as e:
        logger.exception("Scoring node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"scoring_node: {str(e)}")
        return {
            "icp_match_score": 0.0,
            "authority_score": 0.0,
            "revenue_potential": 0.0,
            "composite_score": 0.0,
            "feature_snapshot": {"error": str(e)},
            "errors": errors,
        }


async def strategy_node(state: ForesignalState) -> dict:
    """Strategy node: determines engagement approach based on scores and intent.

    Evaluates composite score, intent class, and buying stage to decide
    the optimal engagement strategy (dm, comment, follow, ignore).
    """
    try:
        composite_score = state.get("composite_score", 0.0)
        intent_class = state.get("intent_class", "noise")
        buying_stage = state.get("buying_stage", "none")
        engagement_decision = state.get("engagement_decision", "ignore")
        recommended_angle = state.get("recommended_angle")
        urgency = state.get("urgency", 1)
        confidence = state.get("confidence", 0.0)

        # Refine engagement decision based on composite score thresholds
        if composite_score >= 70 and intent_class in ("evaluating", "comparing"):
            engagement_decision = "dm"
            timing_delay_hours = _calculate_timing_delay(urgency, buying_stage)
        elif composite_score >= 50 and intent_class in ("evaluating", "comparing", "complaining", "planning"):
            engagement_decision = "comment"
            timing_delay_hours = _calculate_timing_delay(urgency, buying_stage)
        elif composite_score >= 30 and intent_class in ("evaluating", "comparing", "planning"):
            engagement_decision = "follow"
            timing_delay_hours = 24
        elif intent_class == "noise" or composite_score < 20:
            engagement_decision = "ignore"
            timing_delay_hours = 0
            recommended_angle = None
        else:
            # Keep the LLM's recommendation but adjust timing
            timing_delay_hours = _calculate_timing_delay(urgency, buying_stage)

        # Override: low confidence means we should be cautious
        if confidence < 0.3 and engagement_decision == "dm":
            engagement_decision = "comment"

        return {
            "engagement_decision": engagement_decision,
            "recommended_angle": recommended_angle,
            "timing_delay_hours": timing_delay_hours,
        }

    except Exception as e:
        logger.exception("Strategy node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"strategy_node: {str(e)}")
        return {
            "engagement_decision": "ignore",
            "recommended_angle": None,
            "timing_delay_hours": 0,
            "errors": errors,
        }


def _calculate_timing_delay(urgency: int, buying_stage: str | None) -> int:
    """Calculate optimal timing delay in hours based on urgency and buying stage."""
    # Base delay by buying stage
    stage_delays = {
        "decision": 1,
        "consideration": 4,
        "awareness": 12,
        "none": 24,
    }
    base_delay = stage_delays.get(buying_stage or "none", 12)

    # Adjust by urgency (1-5 scale, higher = more urgent = less delay)
    urgency_multiplier = {
        5: 0.25,
        4: 0.5,
        3: 1.0,
        2: 1.5,
        1: 2.0,
    }
    multiplier = urgency_multiplier.get(urgency, 1.0)

    delay = int(base_delay * multiplier)
    # Clamp between 1 and 72 hours
    return max(1, min(72, delay))


async def message_node(state: ForesignalState) -> dict:
    """Message generation node: creates a draft outreach message.

    Uses the configured LLM to generate a contextual, non-salesy message
    based on the signal content, recommended angle, and engagement type.
    """
    try:
        from app.agents.message_agent import generate_outreach_message

        engagement_decision = state.get("engagement_decision", "comment")
        recommended_angle = state.get("recommended_angle", "")
        signal_content = state.get("signal_content", "")
        platform = state.get("platform", "reddit")
        intent_class = state.get("intent_class", "general")
        pain_point = state.get("pain_point")
        buying_stage = state.get("buying_stage", "none")
        metadata = state.get("platform_metadata") or {}

        result = await generate_outreach_message(
            signal_content=signal_content,
            platform=platform,
            action_type=engagement_decision,
            pain_point=pain_point,
            recommended_angle=recommended_angle,
            intent_class=intent_class,
            buying_stage=buying_stage,
            prospect_name=state.get("author_handle"),
            source_url=metadata.get("url") or metadata.get("source_url"),
            required_citation=state.get("suggested_citation"),
        )

        return {
            "generated_message": result.get("generated_message"),
            "message_quality_score": result.get("message_quality_score", 0.0),
            "message_guardrail": result.get("guardrail"),
        }

    except Exception as e:
        logger.exception("Message node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"message_node: {str(e)}")
        return {
            "generated_message": None,
            "message_quality_score": 0.0,
            "errors": errors,
        }


def _assess_message_quality(message: str, engagement_type: str) -> float:
    """Heuristic quality assessment of generated message (0-1)."""
    if not message:
        return 0.0

    score = 0.5  # Base score

    word_count = len(message.split())

    # Length check
    if engagement_type == "dm":
        if 50 <= word_count <= 250:
            score += 0.15
        elif word_count > 250:
            score -= 0.1
    else:
        if 20 <= word_count <= 150:
            score += 0.15
        elif word_count > 150:
            score -= 0.1

    # Check for overly salesy language (penalize)
    salesy_terms = [
        "buy now", "limited time", "special offer", "discount",
        "sign up today", "don't miss", "act now", "exclusive deal",
    ]
    message_lower = message.lower()
    salesy_count = sum(1 for term in salesy_terms if term in message_lower)
    score -= salesy_count * 0.1

    # Check for question marks (engagement signal, positive)
    if "?" in message:
        score += 0.1

    # Check message has some structure
    if "\n" in message:
        score += 0.05

    # Ensure it doesn't start with "Hi," or "Hey," too generically
    if not message_lower.startswith(("hi,", "hey,", "hello,")):
        score += 0.05

    return max(0.0, min(1.0, round(score, 2)))


def should_generate_message(state: ForesignalState) -> str:
    """Conditional edge: decide whether to generate a message after strategy.

    Returns:
        "generate" - proceed to message generation
        "skip" - no engagement needed
        "human_review" - DM requires human approval (Mode A default)
    """
    engagement_decision = state.get("engagement_decision")

    if engagement_decision == "ignore":
        return "skip"
    if engagement_decision == "dm":
        return "human_review"
    return "generate"


def build_agent_graph():
    """Build and compile the full Foresignal agent graph.

    Pipeline: signal -> research -> intent -> scoring -> strategy -> [message | END]
    """
    graph = StateGraph(ForesignalState)

    graph.add_node("signal", _signal_node)
    graph.add_node("research", _research_node)
    graph.add_node("intent", _intent_node)
    graph.add_node("scoring", scoring_node)
    graph.add_node("strategy", strategy_node)
    graph.add_node("message", message_node)

    graph.set_entry_point("signal")
    graph.add_edge("signal", "research")
    graph.add_edge("research", "intent")
    graph.add_edge("intent", "scoring")
    graph.add_edge("scoring", "strategy")

    graph.add_conditional_edges(
        "strategy",
        should_generate_message,
        {"generate": "message", "skip": END, "human_review": END},
    )
    graph.add_edge("message", END)

    return graph.compile()


# Module-level compiled graph instance
agent_graph = build_agent_graph()


async def run_agent_pipeline(
    signal_id: str,
    org_id: str,
    signal_content: str,
    platform: str,
    platform_metadata: dict,
    author_handle: str,
    icp_config: dict,
    scoring_config: dict,
) -> ForesignalState:
    """Execute the full agent pipeline for a single signal.

    Args:
        signal_id: UUID of the signal being processed.
        org_id: UUID of the owning organization.
        signal_content: Raw text content of the signal.
        platform: Platform source (reddit, linkedin).
        platform_metadata: Platform-specific metadata.
        author_handle: Author username/handle.
        icp_config: Organization's ICP configuration.
        scoring_config: Organization's scoring configuration.

    Returns:
        Final state dict with all computed fields.
    """
    initial_state: ForesignalState = {
        "signal_id": signal_id,
        "org_id": org_id,
        "signal_content": signal_content,
        "platform": platform,
        "platform_metadata": platform_metadata,
        "author_handle": author_handle,
        "icp_config": icp_config,
        "scoring_config": scoring_config,
        # Initialize optional fields
        "prospect_data": None,
        "company_data": None,
        "intent_class": None,
        "buying_stage": None,
        "pain_point": None,
        "urgency": None,
        "confidence": None,
        "llm_extraction": None,
        "icp_match_score": None,
        "authority_score": None,
        "intent_probability": None,
        "urgency_weight": None,
        "revenue_potential": None,
        "composite_score": None,
        "feature_snapshot": None,
        "engagement_decision": None,
        "recommended_angle": None,
        "timing_delay_hours": None,
        "generated_message": None,
        "message_quality_score": None,
        "message_guardrail": None,
        "buying_stage_v2": None,
        "counter_signal_type": None,
        "hijack_opportunity": None,
        "receipts": None,
        "suggested_citation": None,
        "errors": [],
        "retry_count": 0,
    }

    result = await agent_graph.ainvoke(initial_state)
    return result
