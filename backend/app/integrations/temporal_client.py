"""Temporal workflows for durable multi-step outreach sequences.

Activates when TEMPORAL_API_KEY is set (Temporal Cloud) or TEMPORAL_ADDRESS
resolves to a reachable host. When unconfigured, outreach still runs via
Celery (eventually-consistent, no durable retry across process restarts).
"""
from __future__ import annotations

import logging
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)


def is_configured() -> bool:
    # Cloud: needs API key. Self-hosted: address set to something other than default.
    has_cloud_key = bool(
        settings.TEMPORAL_API_KEY
        and not settings.TEMPORAL_API_KEY.startswith("your-")
    )
    has_custom_addr = bool(
        settings.TEMPORAL_ADDRESS and settings.TEMPORAL_ADDRESS != "localhost:7233"
    )
    return has_cloud_key or has_custom_addr


class TemporalOrchestrator:
    """Thin wrapper around Temporal Python SDK.

    Because the full temporalio dependency is heavy, we import lazily and
    fall back to returning a stub when unconfigured.
    """

    def __init__(self) -> None:
        self._client: Any = None
        self._attempted = False

    async def _connect(self) -> Any:
        if self._client is not None or self._attempted:
            return self._client
        self._attempted = True
        if not is_configured():
            return None
        try:
            from temporalio.client import Client, TLSConfig  # type: ignore

            tls: TLSConfig | None = None
            if settings.TEMPORAL_API_KEY:
                tls = TLSConfig()
            self._client = await Client.connect(
                settings.TEMPORAL_ADDRESS,
                namespace=settings.TEMPORAL_NAMESPACE,
                api_key=settings.TEMPORAL_API_KEY or None,
                tls=tls,
            )
            return self._client
        except Exception as exc:
            logger.warning("Temporal client unavailable: %s", exc)
            self._client = None
            return None

    async def start_outreach_workflow(
        self,
        *,
        workflow_id: str,
        signal_id: str,
        org_id: str,
        steps: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """Kick off a durable outreach sequence.

        Returns {"workflow_id": ..., "status": "started"|"degraded"|"unavailable"}.
        """
        client = await self._connect()
        if client is None:
            logger.info(
                "Temporal not configured — outreach will run via Celery for signal %s",
                signal_id,
            )
            return {
                "workflow_id": workflow_id,
                "status": "degraded",
                "reason": "temporal_not_configured",
            }
        try:
            # Placeholder: a full Temporal worker + workflow definition is a
            # separate module. Enqueue through the generic workflow runner.
            handle = await client.start_workflow(
                "ForesignalOutreachWorkflow",
                args=[
                    {
                        "signal_id": signal_id,
                        "org_id": org_id,
                        "steps": steps,
                    }
                ],
                id=workflow_id,
                task_queue="foresignal-outreach",
            )
            return {"workflow_id": handle.id, "status": "started"}
        except Exception as exc:
            logger.exception("Temporal start_workflow failed: %s", exc)
            return {
                "workflow_id": workflow_id,
                "status": "unavailable",
                "reason": str(exc),
            }


_orchestrator: TemporalOrchestrator | None = None


def get_temporal_orchestrator() -> TemporalOrchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = TemporalOrchestrator()
    return _orchestrator
