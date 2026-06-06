"""Braintrust pre-send message eval gate.

Activates when BRAINTRUST_API_KEY is set. Scores an outbound draft against
the rubric defined in the Braintrust project. If the score is below the
configured threshold the message is blocked pre-send.

When unconfigured the gate always passes (degraded: no quality block).
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_THRESHOLD = 0.6


def is_configured() -> bool:
    return bool(
        settings.BRAINTRUST_API_KEY
        and not settings.BRAINTRUST_API_KEY.startswith("your-")
    )


@dataclass
class EvalResult:
    passed: bool
    score: float
    reason: str
    rubric: dict[str, float]
    configured: bool


class BraintrustClient:
    BASE_URL = "https://api.braintrust.dev/v1"

    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=15.0,
                headers={
                    "Authorization": f"Bearer {settings.BRAINTRUST_API_KEY}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def score_outreach(
        self,
        *,
        message: str,
        context: dict[str, Any],
        threshold: float = DEFAULT_THRESHOLD,
    ) -> EvalResult:
        """Run the message through a Braintrust scorer.

        Rubric (enforced client-side plus remote LLM judge when configured):
        - personalization: references the source post
        - conciseness: within length bounds
        - non_salesy: no pitchy terms
        - has_question: ends with a conversational hook
        """
        rubric = _local_rubric(message, context)
        local_score = sum(rubric.values()) / max(1, len(rubric))
        if not is_configured():
            return EvalResult(
                passed=local_score >= threshold,
                score=local_score,
                reason="local_rubric_only (Braintrust not configured)",
                rubric=rubric,
                configured=False,
            )
        try:
            client = await self._http()
            project = settings.BRAINTRUST_PROJECT or "foresignal"
            r = await client.post(
                f"{self.BASE_URL}/project/{project}/evaluate",
                json={
                    "input": {"message": message, "context": context},
                    "scorers": ["quality", "personalization", "tone"],
                },
            )
            r.raise_for_status()
            data = r.json()
            remote_score = float(data.get("score", local_score))
            blended = (local_score + remote_score) / 2.0
            return EvalResult(
                passed=blended >= threshold,
                score=blended,
                reason=data.get("reason", "braintrust_judge"),
                rubric={**rubric, "braintrust_remote": remote_score},
                configured=True,
            )
        except Exception as exc:
            logger.warning("Braintrust eval failed, falling back to local: %s", exc)
            return EvalResult(
                passed=local_score >= threshold,
                score=local_score,
                reason=f"braintrust_error: {exc}",
                rubric=rubric,
                configured=True,
            )

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None


def _local_rubric(message: str, context: dict[str, Any]) -> dict[str, float]:
    if not message:
        return {"personalization": 0.0, "conciseness": 0.0, "non_salesy": 0.0, "has_question": 0.0}
    lower = message.lower()
    word_count = len(message.split())
    # Personalization: mentions a quote/phrase from the source
    source = str(context.get("source_content", ""))[:2000].lower()
    personalization = 0.0
    for chunk in [w for w in source.split() if len(w) > 5][:50]:
        if chunk in lower:
            personalization += 0.15
    personalization = min(personalization, 1.0)
    # Conciseness
    if context.get("action_type") == "dm":
        conciseness = 1.0 if 60 <= word_count <= 250 else 0.5
    else:
        conciseness = 1.0 if 25 <= word_count <= 160 else 0.5
    # Non-salesy
    salesy = [
        "buy now", "limited time", "discount", "act now", "don't miss",
        "book a demo", "schedule a call", "free trial",
    ]
    non_salesy = max(0.0, 1.0 - 0.25 * sum(1 for t in salesy if t in lower))
    # Has question
    has_question = 1.0 if "?" in message else 0.0
    return {
        "personalization": round(personalization, 3),
        "conciseness": round(conciseness, 3),
        "non_salesy": round(non_salesy, 3),
        "has_question": round(has_question, 3),
    }


_client: BraintrustClient | None = None


def get_braintrust_client() -> BraintrustClient:
    global _client
    if _client is None:
        _client = BraintrustClient()
    return _client
