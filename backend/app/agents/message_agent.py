"""Message agent: generates personalized outreach using the configured LLM.

This module provides a standalone message generation function that can be
called from the engagement service outside the LangGraph pipeline.
"""

import logging

from app.core.llm import generate_text
from app.integrations.braintrust_client import get_braintrust_client

logger = logging.getLogger(__name__)


async def generate_outreach_message(
    signal_content: str,
    platform: str,
    action_type: str,
    pain_point: str | None = None,
    recommended_angle: str | None = None,
    intent_class: str | None = None,
    buying_stage: str | None = None,
    prospect_name: str | None = None,
    org_name: str | None = None,
    source_url: str | None = None,
    required_citation: str | None = None,
) -> dict:
    """Generate a personalized outreach message using the configured LLM.

    Args:
        signal_content: The original signal/post content.
        platform: Platform source (reddit, linkedin, etc.).
        action_type: "dm" or "comment".
        pain_point: Identified pain point from intent analysis.
        recommended_angle: Suggested approach from strategy agent.
        intent_class: Classified intent type.
        buying_stage: Current buying stage.
        prospect_name: Name or handle of the prospect.
        org_name: Name of the organization sending the message.

    Returns:
        dict with keys: generated_message, message_quality_score
    """
    try:
        message_type = "direct message" if action_type == "dm" else "public comment reply"
        max_words = 250 if action_type == "dm" else 150

        system_prompt = f"""You are a professional B2B outreach specialist. Generate a context-aware, non-spammy {message_type} for {platform}.

RULES:
- Be genuinely helpful, not salesy
- Lead with value, not a pitch
- Reference their specific situation from the original post
- Include one short quote or close paraphrase from the post as the opening context
- Keep it concise (under {max_words} words)
- Sound human and authentic, not like a bot or template
- Do NOT mention your product name directly unless naturally relevant
- Focus on solving their problem first
- Include a thoughtful question to encourage dialogue
- Match the tone and formality level of the platform

CONTEXT:
- Their intent: {intent_class or 'general inquiry'}
- Their buying stage: {buying_stage or 'unknown'}
- Their pain point: {pain_point or 'not identified'}
- Suggested angle: {recommended_angle or 'be helpful and provide value'}
- Prospect: {prospect_name or 'unknown'}
- Your organization: {org_name or 'our team'}"""

        citation_hint = required_citation or _extract_citation(signal_content)
        user_prompt = f"""Original post/comment:
\"\"\"{signal_content[:2000]}\"\"\"

Write a {message_type} that:
1. References this exact source context early: "{citation_hint}"
2. Addresses their situation using the suggested angle
3. Provides genuine value or insight
4. Ends with a natural conversational hook
5. Does not ask for a demo unless the prospect explicitly asked for vendors

Be authentic and helpful. Do not use generic openers like "Hi there!" or "Great post!"."""

        generated_message = await generate_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=0.7,
            max_tokens=600,
        )
        quality_score = assess_message_quality(generated_message, action_type)
        guardrail = await validate_cite_the_post_guardrail(
            generated_message or "",
            signal_content=signal_content,
            source_url=source_url,
            action_type=action_type,
            required_citation=citation_hint,
        )
        if not guardrail["passed"]:
            quality_score = min(quality_score, 49.0)

        return {
            "generated_message": generated_message,
            "message_quality_score": quality_score,
            "guardrail": guardrail,
        }

    except Exception as e:
        logger.exception("Message generation failed: %s", str(e))
        return {
            "generated_message": None,
            "message_quality_score": 0.0,
            "error": str(e),
        }


async def validate_cite_the_post_guardrail(
    message: str,
    *,
    signal_content: str,
    source_url: str | None = None,
    action_type: str = "comment",
    required_citation: str | None = None,
) -> dict:
    """Block outreach that does not cite the actual community post.

    This is the anti-"AI slop" guardrail: the generated message must include
    a meaningful phrase from the original post and then pass the local/Braintrust
    quality rubric.
    """
    citation = required_citation or _extract_citation(signal_content)
    message_lower = (message or "").lower()
    tokens = [tok for tok in citation.lower().split() if len(tok) > 4]
    overlap = sum(1 for tok in tokens[:12] if tok in message_lower)
    cited = overlap >= max(1, min(3, len(tokens)))

    eval_result = await get_braintrust_client().score_outreach(
        message=message,
        context={
            "source_content": signal_content,
            "source_url": source_url,
            "action_type": action_type,
            "required_citation": citation,
        },
    )
    passed = cited and eval_result.passed
    return {
        "passed": passed,
        "citation_required": citation,
        "citation_detected": cited,
        "braintrust_configured": eval_result.configured,
        "eval_score": eval_result.score,
        "eval_reason": eval_result.reason,
        "rubric": eval_result.rubric,
        "source_url": source_url,
    }


def _extract_citation(signal_content: str) -> str:
    cleaned = " ".join((signal_content or "").strip().split())
    if not cleaned:
        return "the issue you described"
    sentences = [s.strip() for s in cleaned.replace("?", ".").replace("!", ".").split(".") if s.strip()]
    candidate = max(sentences, key=len) if sentences else cleaned
    words = candidate.split()
    return " ".join(words[:18])


def assess_message_quality(message: str, action_type: str) -> float:
    """Score message quality from 0 to 100 based on heuristics.

    Evaluates: personalization signals, length appropriateness, tone,
    structure, and absence of spammy language.
    """
    if not message:
        return 0.0

    score = 50.0  # Base score
    word_count = len(message.split())
    message_lower = message.lower()

    # ── Length appropriateness ───────────────────────────────
    if action_type == "dm":
        if 60 <= word_count <= 250:
            score += 12.0
        elif word_count < 30:
            score -= 10.0
        elif word_count > 300:
            score -= 8.0
    else:  # comment
        if 25 <= word_count <= 150:
            score += 12.0
        elif word_count < 15:
            score -= 10.0
        elif word_count > 200:
            score -= 8.0

    # ── Personalization signals ─────────────────────────────
    personalization_markers = [
        "you mentioned", "your post", "you said", "your situation",
        "your team", "your company", "based on what you",
        "it sounds like", "from what you described",
    ]
    personalization_count = sum(
        1 for marker in personalization_markers if marker in message_lower
    )
    score += min(personalization_count * 5.0, 15.0)

    # ── Question engagement ─────────────────────────────────
    question_count = message.count("?")
    if 1 <= question_count <= 3:
        score += 8.0
    elif question_count == 0:
        score -= 5.0
    elif question_count > 3:
        score -= 3.0

    # ── Spammy language penalty ─────────────────────────────
    salesy_terms = [
        "buy now", "limited time", "special offer", "discount",
        "sign up today", "don't miss", "act now", "exclusive deal",
        "guaranteed", "risk-free", "no obligation", "click here",
        "book a demo", "schedule a call", "free trial",
    ]
    salesy_count = sum(1 for term in salesy_terms if term in message_lower)
    score -= salesy_count * 8.0

    # ── Generic opener penalty ──────────────────────────────
    generic_openers = [
        "hi there", "hey there", "great post", "great question",
        "thanks for sharing", "interesting post",
    ]
    for opener in generic_openers:
        if message_lower.startswith(opener):
            score -= 5.0
            break

    # ── Structure bonus ─────────────────────────────────────
    if "\n" in message:
        score += 3.0

    # ── Clamp to 0-100 ──────────────────────────────────────
    return max(0.0, min(100.0, round(score, 1)))
