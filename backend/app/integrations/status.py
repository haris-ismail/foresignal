"""Central registry for integration status.

Exposed via GET /api/v1/integrations/status so the frontend can:
  - light up features when the credential is supplied
  - show a "Coming Soon" surface with the exact env keys needed when it isn't
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any

from app.core.config import settings
from app.integrations import (
    apify_client,
    braintrust_client,
    calendly_client,
    cohere_client,
    langsmith_client,
    mem0_client,
    neo4j_client,
    temporal_client,
)
from app.integrations import github as github_module


@dataclass
class IntegrationStatus:
    key: str
    name: str
    description: str
    features: list[str]
    required_env: list[str]
    configured: bool
    coming_soon_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _llm_configured() -> bool:
    return bool(
        (settings.ANTHROPIC_API_KEY and not settings.ANTHROPIC_API_KEY.startswith("your-"))
        or (
            settings.AZURE_OPENAI_API_KEY
            and not settings.AZURE_OPENAI_API_KEY.startswith("your-")
            and settings.AZURE_OPENAI_ENDPOINT
            and settings.AZURE_OPENAI_DEPLOYMENT
        )
    )


def _reddit_configured() -> bool:
    return bool(
        settings.REDDIT_CLIENT_ID
        and settings.REDDIT_CLIENT_SECRET
        and not settings.REDDIT_CLIENT_ID.startswith("your-")
    )


def _sendgrid_configured() -> bool:
    return bool(
        settings.SENDGRID_API_KEY and not settings.SENDGRID_API_KEY.startswith("your-")
    )


def _google_configured() -> bool:
    return bool(
        settings.GOOGLE_CLIENT_ID
        and settings.GOOGLE_CLIENT_SECRET
        and not settings.GOOGLE_CLIENT_ID.startswith("your-")
    )


def _github_configured() -> bool:
    token = getattr(settings, "GITHUB_TOKEN", "") or ""
    return bool(token and not token.startswith("your-"))


def get_integration_statuses() -> list[IntegrationStatus]:
    return [
        IntegrationStatus(
            key="hackernews",
            name="HackerNews",
            description="Buying-intent signal ingestion from Ask HN, Show HN, and the new-stories feed.",
            features=[
                "Free, no auth required",
                "Keyword filter over titles + selftext",
                "Top-comment expansion",
            ],
            required_env=[],
            configured=True,
            coming_soon_message=None,
        ),
        IntegrationStatus(
            key="github",
            name="GitHub Issues",
            description="Competitor/ecosystem buying-intent signals from open repository issues and discussions.",
            features=[
                "Issue title + body keyword filter",
                "Top-comment expansion",
                "Higher rate limit (5000/hr) with optional GITHUB_TOKEN",
            ],
            required_env=["GITHUB_TOKEN (optional)"],
            configured=True,
            coming_soon_message=None
            if _github_configured()
            else "Working at 60 req/hr (anonymous). Set GITHUB_TOKEN (a free Personal Access Token, no scopes needed for public repos) to raise to 5000 req/hr.",
        ),
        IntegrationStatus(
            key="claude",
            name="Claude (Anthropic)",
            description="Intent extraction, message generation, and strategy reasoning.",
            features=[
                "Buying-stage classification",
                "Counter-signal detection",
                "Personalized outreach drafting",
            ],
            required_env=["ANTHROPIC_API_KEY"],
            configured=_llm_configured(),
            coming_soon_message=None
            if _llm_configured()
            else "Add ANTHROPIC_API_KEY (or Azure OpenAI keys) to unlock intent analysis and message drafting.",
        ),
        IntegrationStatus(
            key="reddit",
            name="Reddit",
            description="Community signal ingestion from public subreddits and threads.",
            features=["Automated signal ingestion", "Thread-level context"],
            required_env=["REDDIT_CLIENT_ID", "REDDIT_CLIENT_SECRET"],
            configured=_reddit_configured(),
            coming_soon_message=None
            if _reddit_configured()
            else "Create a Reddit script app and drop the client id/secret to start streaming signals.",
        ),
        IntegrationStatus(
            key="sendgrid",
            name="SendGrid",
            description="Transactional email: verification, invites, approval alerts.",
            features=["Email verification", "Team invites", "Digest emails"],
            required_env=["SENDGRID_API_KEY", "SENDGRID_FROM_EMAIL"],
            configured=_sendgrid_configured(),
            coming_soon_message=None
            if _sendgrid_configured()
            else "Add SENDGRID_API_KEY to send verification, invite, and digest emails.",
        ),
        IntegrationStatus(
            key="google",
            name="Google OAuth",
            description="Sign in with Google.",
            features=["OAuth login", "Domain claim"],
            required_env=["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"],
            configured=_google_configured(),
            coming_soon_message=None
            if _google_configured()
            else "Register an OAuth client in Google Cloud and paste the credentials to enable SSO.",
        ),
        IntegrationStatus(
            key="neo4j",
            name="Prospect Graph (Neo4j)",
            description="Warm-intro pathfinding from public community co-activity.",
            features=[
                "Shortest-path warm intros",
                "Community co-activity clustering",
                "Centrality-ranked influencers",
            ],
            required_env=["NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD"],
            configured=neo4j_client.is_configured(),
            coming_soon_message=None
            if neo4j_client.is_configured()
            else "Spin up a Neo4j AuraDB instance and paste the bolt URI + credentials — warm-intro paths light up automatically.",
        ),
        IntegrationStatus(
            key="mem0",
            name="Prospect Memory (Mem0)",
            description="Long-term memory accumulation per prospect across engagements.",
            features=[
                "Longitudinal prospect profile",
                "Conversation recall",
                "Preference tracking",
            ],
            required_env=["MEM0_API_KEY"],
            configured=mem0_client.is_configured(),
            coming_soon_message=None
            if mem0_client.is_configured()
            else "Drop in MEM0_API_KEY to enrich prospect memory. Local fallback is active until then.",
        ),
        IntegrationStatus(
            key="temporal",
            name="Durable Workflows (Temporal)",
            description="Multi-step outreach sequences with durable retry and compensation.",
            features=[
                "Survives restarts and deploys",
                "Built-in retries and timers",
                "Compensation on reply / opt-out",
            ],
            required_env=["TEMPORAL_ADDRESS", "TEMPORAL_API_KEY"],
            configured=temporal_client.is_configured(),
            coming_soon_message=None
            if temporal_client.is_configured()
            else "Point TEMPORAL_ADDRESS to Temporal Cloud (or a local server) and supply TEMPORAL_API_KEY to upgrade Celery sequences to durable workflows.",
        ),
        IntegrationStatus(
            key="apify",
            name="Web Enrichment (Apify)",
            description="Scrape company sites and social profiles for deeper signal context.",
            features=[
                "Company site enrichment",
                "LinkedIn profile enrichment",
                "Custom actor runs",
            ],
            required_env=["APIFY_API_TOKEN"],
            configured=apify_client.is_configured(),
            coming_soon_message=None
            if apify_client.is_configured()
            else "Create an Apify token to run enrichment actors on high-intent accounts.",
        ),
        IntegrationStatus(
            key="cohere",
            name="Embeddings & Rerank (Cohere)",
            description="Semantic search over signals and LLM-grade rerank for lists.",
            features=[
                "Semantic signal search",
                "Rerank top prospects",
                "Backfill pgvector embeddings",
            ],
            required_env=["COHERE_API_KEY"],
            configured=cohere_client.is_configured(),
            coming_soon_message=None
            if cohere_client.is_configured()
            else "Add COHERE_API_KEY to unlock semantic search and embedding backfill for pgvector.",
        ),
        IntegrationStatus(
            key="calendly",
            name="Meeting Booking (Calendly)",
            description="In-message scheduling links and booking-webhook attribution.",
            features=[
                "Single-use scheduling links",
                "Booking-triggered outcome creation",
                "Meeting attribution to source thread",
            ],
            required_env=[
                "CALENDLY_CLIENT_ID",
                "CALENDLY_CLIENT_SECRET",
                "CALENDLY_WEBHOOK_SIGNING_KEY",
            ],
            configured=calendly_client.is_configured(),
            coming_soon_message=None
            if calendly_client.is_configured()
            else "Register a Calendly OAuth app to let agents drop scheduling links in messages and auto-attribute bookings.",
        ),
        IntegrationStatus(
            key="langsmith",
            name="Agent Tracing (LangSmith)",
            description="Full trace of every LangGraph run for prompt debugging.",
            features=["Run replay", "Prompt diffing", "Latency breakdown"],
            required_env=["LANGCHAIN_API_KEY", "LANGCHAIN_TRACING_V2"],
            configured=langsmith_client.is_configured(),
            coming_soon_message=None
            if langsmith_client.is_configured()
            else "Add LANGCHAIN_API_KEY and set LANGCHAIN_TRACING_V2=true to stream agent traces.",
        ),
        IntegrationStatus(
            key="braintrust",
            name="Message Eval Gate (Braintrust)",
            description="Pre-send quality check on every AI-drafted outreach message.",
            features=[
                "Automated rubric scoring",
                "Block sends below threshold",
                "Regression tracking",
            ],
            required_env=["BRAINTRUST_API_KEY"],
            configured=braintrust_client.is_configured(),
            coming_soon_message=None
            if braintrust_client.is_configured()
            else "Set BRAINTRUST_API_KEY to run Braintrust judges alongside the local rubric.",
        ),
    ]


def get_public_auth_providers() -> dict[str, bool]:
    """Publicly-safe subset of integration status for the (unauthenticated)
    login page. Only exposes which third-party auth providers are configured —
    never env keys, descriptions, or the full integration list.
    """
    return {"google": _google_configured()}


def get_integration_status_dict() -> dict[str, Any]:
    statuses = get_integration_statuses()
    return {
        "integrations": [s.to_dict() for s in statuses],
        "summary": {
            "configured_count": sum(1 for s in statuses if s.configured),
            "total_count": len(statuses),
            "coming_soon": [s.key for s in statuses if not s.configured],
        },
    }
