"""Intent classification agent: extracts structured buying intent with the configured LLM."""

import json
import logging

from app.agents.state import ForesignalState
from app.core.llm import generate_text

logger = logging.getLogger(__name__)

INTENT_SYSTEM_PROMPT = """You are an expert B2B sales intelligence analyst with 15 years of experience identifying buying intent signals from online communities.

Your task: Analyze the provided community post/comment and extract structured buying intent data. Respond ONLY with valid JSON. No preamble. No explanation.

INPUT: You will receive:
- platform: "reddit" | "linkedin"
- content: the raw post/comment text
- author_context: available author profile data
- icp_config: the organization's ICP parameters

OUTPUT FORMAT (strict JSON):
{
    "intent_class": "evaluating"|"complaining"|"comparing"|"planning"|"general"|"noise",
    "buying_stage": "awareness"|"consideration"|"decision"|"none",
    "buying_stage_v2": "problem_aware"|"solution_aware"|"vendor_evaluating"|"in_poc"|"post_purchase"|"regret"|"none",
    "counter_signal_type": "already_purchased_competitor"|"already_purchased_us"|"rejected_us"|"churned_from_competitor"|"churned_from_us"|"burned_by_outreach"|"out_of_icp"|null,
    "hijack_opportunity": "competitor_alternatives_ask"|"competitor_complaint"|"stack_replacement"|"feature_gap"|"none",
    "pain_point": "<specific pain extracted, max 50 words, null if none>",
    "urgency": 1-5,
    "company_mentioned": "<company name if extractable, null if not>",
    "role_mentioned": "<role/title if mentioned, null if not>",
    "competitive_mentions": ["<tool1>", "<tool2>"],
    "icp_match_signals": ["<signal1>", "<signal2>"],
    "red_flags": ["<flag1>"],
    "receipts": [{"feature": "<field>", "contribution": "<value>", "evidence_quote": "<exact quote>", "confidence": 0.0-1.0}],
    "suggested_citation": "<short exact phrase from the post that outbound must cite>",
    "engagement_recommendation": "dm"|"comment"|"follow"|"ignore",
    "recommended_angle": "<one sentence value angle for outreach, null if ignore>",
    "confidence": 0.0-1.0
}

CLASSIFICATION RULES:
- "evaluating": explicitly comparing tools, asking for recommendations, trials
- "complaining": frustrated with current solution (high intent if ICP match)
- "comparing": head-to-head vendor comparison post
- "planning": buying in future, building business case, researching
- "general": tangentially relevant, low priority
- "noise": no buying intent, spam, unrelated

ANTI-SPAM GUARDRAILS: Never recommend DM if:
- Post is > 72 hours old (urgency decays)
- Author has engaged with 3+ vendor replies in same thread
- Content is a support complaint, not an evaluation
- The company clearly does not match ICP parameters

COUNTER-SIGNAL RULES:
- If the author says they already bought, selected, implemented, or signed with a vendor, set counter_signal_type.
- If the author says they rejected us, churned, or asks vendors to stop contacting them, set counter_signal_type.
- Counter-signals should downgrade engagement_recommendation to "follow" or "ignore" unless the useful action is public education.

RECEIPTS:
- Every major classification must include the exact quote that caused it.
- suggested_citation must be an exact phrase from the source post, under 30 words."""


def _build_user_message(state: ForesignalState) -> str:
    """Build the user message payload for the LLM from current state."""
    author_context = {}
    prospect_data = state.get("prospect_data") or {}
    platform_metadata = state.get("platform_metadata") or {}

    # Build author context from available data
    if prospect_data:
        author_context = {
            "handle": state.get("author_handle", ""),
            "roles_mentioned": prospect_data.get("roles_mentioned", []),
            "primary_role": prospect_data.get("primary_role"),
            "account_karma": prospect_data.get("account_karma"),
            "account_age_days": prospect_data.get("account_age_days"),
            "is_verified": prospect_data.get("is_verified", False),
            "team_size_mentioned": prospect_data.get("team_size_mentioned"),
        }
    else:
        author_context = {
            "handle": state.get("author_handle", ""),
            "account_karma": platform_metadata.get("author_karma"),
            "account_age_days": platform_metadata.get("account_age_days"),
        }

    # Include company context if available
    company_data = state.get("company_data") or {}
    if company_data:
        author_context["company_data"] = {
            "primary_company": company_data.get("primary_company"),
            "detected_industries": company_data.get("detected_industries", []),
            "estimated_company_size": company_data.get("estimated_company_size"),
            "tools_in_use": company_data.get("tools_in_use", {}),
        }

    # Add content age for anti-spam guardrail
    content_age_hours = platform_metadata.get("content_age_hours")
    if content_age_hours is not None:
        author_context["content_age_hours"] = round(content_age_hours, 1)

    payload = {
        "platform": state.get("platform", "unknown"),
        "content": state.get("signal_content", ""),
        "author_context": author_context,
        "icp_config": state.get("icp_config", {}),
    }

    return json.dumps(payload, default=str)


def _parse_llm_response(raw_response: str) -> dict:
    """Parse and validate the LLM JSON response."""
    # Strip any markdown code fences if present
    cleaned = raw_response.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        # Remove first and last lines (code fences)
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)

    parsed = json.loads(cleaned)

    # Validate and clamp values
    valid_intent_classes = {"evaluating", "complaining", "comparing", "planning", "general", "noise"}
    valid_buying_stages = {"awareness", "consideration", "decision", "none"}
    valid_buying_stages_v2 = {
        "problem_aware",
        "solution_aware",
        "vendor_evaluating",
        "in_poc",
        "post_purchase",
        "regret",
        "none",
    }
    valid_counter_signals = {
        "already_purchased_competitor",
        "already_purchased_us",
        "rejected_us",
        "churned_from_competitor",
        "churned_from_us",
        "burned_by_outreach",
        "out_of_icp",
        None,
    }
    valid_hijack = {
        "competitor_alternatives_ask",
        "competitor_complaint",
        "stack_replacement",
        "feature_gap",
        "none",
    }
    valid_recommendations = {"dm", "comment", "follow", "ignore"}

    if parsed.get("intent_class") not in valid_intent_classes:
        parsed["intent_class"] = "general"

    if parsed.get("buying_stage") not in valid_buying_stages:
        parsed["buying_stage"] = "none"
    if parsed.get("buying_stage_v2") not in valid_buying_stages_v2:
        parsed["buying_stage_v2"] = _map_buying_stage_v2(parsed.get("buying_stage"))
    if parsed.get("counter_signal_type") not in valid_counter_signals:
        parsed["counter_signal_type"] = None
    if parsed.get("hijack_opportunity") not in valid_hijack:
        parsed["hijack_opportunity"] = "none"

    if parsed.get("engagement_recommendation") not in valid_recommendations:
        parsed["engagement_recommendation"] = "ignore"

    # Clamp urgency to 1-5
    urgency = parsed.get("urgency", 1)
    if not isinstance(urgency, (int, float)):
        urgency = 1
    parsed["urgency"] = max(1, min(5, int(urgency)))

    # Clamp confidence to 0.0-1.0
    confidence = parsed.get("confidence", 0.0)
    if not isinstance(confidence, (int, float)):
        confidence = 0.0
    parsed["confidence"] = max(0.0, min(1.0, float(confidence)))

    # Ensure list fields are lists
    for list_field in ["competitive_mentions", "icp_match_signals", "red_flags", "receipts"]:
        if not isinstance(parsed.get(list_field), list):
            parsed[list_field] = []

    return parsed


def _map_buying_stage_v2(stage: str | None) -> str:
    mapping = {
        "awareness": "problem_aware",
        "consideration": "solution_aware",
        "decision": "vendor_evaluating",
        "none": "none",
    }
    return mapping.get(stage or "none", "none")


async def intent_node(state: ForesignalState) -> dict:
    """Intent classification node: calls the configured LLM for structured intent extraction.

    Sends signal content with author context and ICP config to the LLM,
    then parses the structured JSON response into state fields.
    """
    try:
        user_message = _build_user_message(state)

        raw_content = await generate_text(
            system_prompt=INTENT_SYSTEM_PROMPT,
            user_prompt=user_message,
            temperature=0.1,
            max_tokens=1000,
            json_mode=True,
        )
        if not raw_content:
            raise ValueError("Empty response from LLM")

        llm_extraction = _parse_llm_response(raw_content)

        # Map urgency integer to a weight (normalized 0-1)
        urgency_value = llm_extraction.get("urgency", 1)
        urgency_weight = urgency_value / 5.0

        # Map confidence as intent probability
        intent_probability = llm_extraction.get("confidence", 0.0)

        # Determine engagement decision with anti-spam overrides
        engagement_decision = llm_extraction.get("engagement_recommendation", "ignore")
        platform_metadata = state.get("platform_metadata") or {}
        content_age_hours = platform_metadata.get("content_age_hours")

        # Anti-spam override: if post is too old, downgrade DM to comment or follow
        if engagement_decision == "dm" and content_age_hours is not None and content_age_hours > 72:
            engagement_decision = "comment"
            llm_extraction["anti_spam_override"] = "post_age_exceeded_72h"
        if llm_extraction.get("counter_signal_type") and engagement_decision == "dm":
            engagement_decision = "follow"
            llm_extraction["anti_spam_override"] = "counter_signal_detected"

        return {
            "intent_class": llm_extraction.get("intent_class"),
            "buying_stage": llm_extraction.get("buying_stage"),
            "pain_point": llm_extraction.get("pain_point"),
            "urgency": urgency_value,
            "confidence": intent_probability,
            "llm_extraction": llm_extraction,
            "intent_probability": intent_probability,
            "urgency_weight": urgency_weight,
            "engagement_decision": engagement_decision,
            "recommended_angle": llm_extraction.get("recommended_angle"),
            "buying_stage_v2": llm_extraction.get("buying_stage_v2"),
            "counter_signal_type": llm_extraction.get("counter_signal_type"),
            "hijack_opportunity": llm_extraction.get("hijack_opportunity"),
            "receipts": llm_extraction.get("receipts", []),
            "suggested_citation": llm_extraction.get("suggested_citation"),
        }

    except json.JSONDecodeError as e:
        logger.exception("Failed to parse LLM response as JSON: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"intent_node: JSON parse error - {str(e)}")
        return {
            "intent_class": "noise",
            "buying_stage": "none",
            "pain_point": None,
            "urgency": 1,
            "confidence": 0.0,
            "llm_extraction": {"error": str(e), "raw_response_available": True},
            "intent_probability": 0.0,
            "urgency_weight": 0.2,
            "engagement_decision": "ignore",
            "recommended_angle": None,
            "errors": errors,
        }

    except Exception as e:
        logger.exception("Intent agent node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"intent_node: {str(e)}")
        return {
            "intent_class": "noise",
            "buying_stage": "none",
            "pain_point": None,
            "urgency": 1,
            "confidence": 0.0,
            "llm_extraction": {"error": str(e)},
            "intent_probability": 0.0,
            "urgency_weight": 0.2,
            "engagement_decision": "ignore",
            "recommended_angle": None,
            "errors": errors,
        }
