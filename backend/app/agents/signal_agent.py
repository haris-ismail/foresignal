"""Signal agent node: preprocesses signal content and extracts basic metadata."""

import logging
import re
from datetime import datetime, timezone

from app.agents.state import ForesignalState

logger = logging.getLogger(__name__)

# Common title/role patterns found in social media posts
ROLE_PATTERNS = [
    r"\b(?:I(?:'m| am) (?:a |an |the )?)([\w\s]+?(?:engineer|developer|manager|director|"
    r"vp|cto|ceo|cfo|coo|founder|co-founder|head of|lead|architect|analyst|consultant|"
    r"admin|administrator|devops|sre|product\s+manager|pm|designer|data\s+scientist))\b",
    r"\b(?:as (?:a |an |the )?)([\w\s]+?(?:engineer|developer|manager|director|"
    r"vp|cto|ceo|cfo|coo|founder|co-founder|head of|lead|architect|analyst|consultant))\b",
    r"\b(?:my role (?:is|as) (?:a |an |the )?)([\w\s]+?)(?:\.|,|\s+at\b|\s+in\b)",
]

# Patterns indicating company mentions
COMPANY_PATTERNS = [
    r"\b(?:at|work(?:ing)? (?:at|for)|joined|company[:\s]+)([\w\s&.]+?)(?:\.|,|\s+and\b|\s+where\b|\s+as\b)",
    r"\b(?:our company|my company|our org(?:anization)?)[,\s]+([A-Z][\w\s&.]+?)(?:\.|,|\s)",
    r"\b(?:we at|here at)\s+([A-Z][\w\s&.]+?)(?:\s+are\b|\s+have\b|\s+use\b|\.|,)",
]

# Urgency signal keywords
URGENCY_KEYWORDS = {
    "high": [
        "asap", "urgent", "immediately", "right now", "this week",
        "deadline", "emergency", "critical", "blocking", "need today",
    ],
    "medium": [
        "soon", "next quarter", "planning to", "looking to",
        "considering", "evaluating", "next month", "timeline",
    ],
    "low": [
        "someday", "eventually", "no rush", "just curious",
        "hypothetically", "wondering", "in the future",
    ],
}


def _extract_roles(content: str) -> list[str]:
    """Extract role/title mentions from content."""
    roles = []
    content_lower = content.lower()
    for pattern in ROLE_PATTERNS:
        matches = re.findall(pattern, content_lower, re.IGNORECASE)
        for match in matches:
            cleaned = match.strip()
            if 3 < len(cleaned) < 60:
                roles.append(cleaned)
    return roles


def _extract_companies(content: str) -> list[str]:
    """Extract company name mentions from content."""
    companies = []
    for pattern in COMPANY_PATTERNS:
        matches = re.findall(pattern, content, re.IGNORECASE)
        for match in matches:
            cleaned = match.strip()
            if 2 < len(cleaned) < 80:
                companies.append(cleaned)
    return companies


def _assess_urgency(content: str) -> str:
    """Assess urgency level from content keywords."""
    content_lower = content.lower()
    for level in ["high", "medium", "low"]:
        for keyword in URGENCY_KEYWORDS[level]:
            if keyword in content_lower:
                return level
    return "unknown"


def _extract_content_length_bucket(content: str) -> str:
    """Categorize content by length."""
    length = len(content)
    if length < 100:
        return "short"
    elif length < 500:
        return "medium"
    elif length < 1500:
        return "long"
    return "very_long"


def _count_questions(content: str) -> int:
    """Count the number of questions in content."""
    return content.count("?")


def _detect_comparison_language(content: str) -> bool:
    """Detect if content contains comparison language."""
    comparison_terms = [
        " vs ", " versus ", " compared to ", " better than ",
        " worse than ", " alternative to ", " instead of ",
        " switch from ", " migrate from ", " moving from ",
        " or should I ", " which is better", " pros and cons",
    ]
    content_lower = content.lower()
    return any(term in content_lower for term in comparison_terms)


def signal_node(state: ForesignalState) -> dict:
    """Preprocess signal content and extract basic metadata.

    This node enriches the state with extracted metadata from the raw
    signal content before passing to downstream agents.
    """
    try:
        content = state.get("signal_content", "")
        platform = state.get("platform", "")
        platform_metadata = state.get("platform_metadata", {})

        # Extract roles and companies from content
        extracted_roles = _extract_roles(content)
        extracted_companies = _extract_companies(content)

        # Basic content analysis
        urgency_hint = _assess_urgency(content)
        content_bucket = _extract_content_length_bucket(content)
        question_count = _count_questions(content)
        has_comparison = _detect_comparison_language(content)

        # Calculate content age from platform metadata if available
        source_timestamp_str = platform_metadata.get("source_timestamp")
        content_age_hours = None
        if source_timestamp_str:
            try:
                if isinstance(source_timestamp_str, (int, float)):
                    source_dt = datetime.fromtimestamp(source_timestamp_str, tz=timezone.utc)
                else:
                    source_dt = datetime.fromisoformat(str(source_timestamp_str))
                delta = datetime.now(timezone.utc) - source_dt
                content_age_hours = delta.total_seconds() / 3600
            except (ValueError, TypeError, OSError):
                content_age_hours = None

        # Build enriched platform metadata
        enriched_metadata = {
            **platform_metadata,
            "extracted_roles": extracted_roles,
            "extracted_companies": extracted_companies,
            "urgency_hint": urgency_hint,
            "content_length_bucket": content_bucket,
            "question_count": question_count,
            "has_comparison_language": has_comparison,
            "content_age_hours": content_age_hours,
            "word_count": len(content.split()),
        }

        return {
            "platform_metadata": enriched_metadata,
        }

    except Exception as e:
        logger.exception("Signal agent node failed: %s", str(e))
        errors = list(state.get("errors", []))
        errors.append(f"signal_node: {str(e)}")
        return {"errors": errors}
