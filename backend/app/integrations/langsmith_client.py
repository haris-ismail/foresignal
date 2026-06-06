"""LangSmith agent tracing.

Activates when LANGCHAIN_API_KEY is set AND LANGCHAIN_TRACING_V2 is true.
Sets the environment variables that the LangChain/LangGraph SDK picks up
automatically — no direct SDK calls needed.
"""
from __future__ import annotations

import logging
import os

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    return bool(
        settings.LANGCHAIN_API_KEY
        and not settings.LANGCHAIN_API_KEY.startswith("your-")
        and settings.LANGCHAIN_TRACING_V2
    )


def configure_environment() -> bool:
    """Wire LangSmith tracing by exporting the env vars LangChain looks for.

    Call once at startup. Returns True if tracing is actually enabled.
    """
    if not is_configured():
        return False
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT or "foresignal"
    logger.info(
        "LangSmith tracing enabled",
        extra={"project": settings.LANGCHAIN_PROJECT or "foresignal"},
    )
    return True
