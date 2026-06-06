"""HubSpot CRM integration client using CRM v3 API."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

HUBSPOT_BASE_URL = "https://api.hubapi.com"


class HubSpotClient:
    """Async client for HubSpot CRM API interactions."""

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key
        self._client = httpx.AsyncClient(
            base_url=HUBSPOT_BASE_URL,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def create_contact(
        self, signal_data: dict[str, Any], prospect_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a Contact in HubSpot from signal + prospect data.

        Returns dict with HubSpot contact ID and success status.
        """
        # Build note from signal metadata
        signal_note = (
            f"Signal Source: {signal_data.get('platform', 'unknown')}\n"
            f"Signal URL: {signal_data.get('url', 'N/A')}\n"
            f"Signal Content: {signal_data.get('content', '')[:500]}\n"
            f"Signal Score: {signal_data.get('score', 'N/A')}\n"
            f"Detected At: {signal_data.get('created_at', 'N/A')}"
        )

        properties: dict[str, Any] = {
            "firstname": prospect_data.get("first_name", ""),
            "lastname": prospect_data.get(
                "last_name", prospect_data.get("author_handle", "Unknown")
            ),
            "email": prospect_data.get("email", ""),
            "company": prospect_data.get("company", ""),
            "jobtitle": prospect_data.get("title", ""),
            "website": prospect_data.get("domain", ""),
            "hs_lead_status": "NEW",
            "foresignal_signal_notes": signal_note,
        }

        # Remove empty string values
        properties = {k: v for k, v in properties.items() if v}

        payload: dict[str, Any] = {"properties": properties}

        try:
            response = await self._client.post(
                "/crm/v3/objects/contacts", json=payload
            )
            response.raise_for_status()
            data = response.json()
            contact_id: str = data.get("id", "")
            logger.info("Created HubSpot Contact: %s", contact_id)
            return {"id": contact_id, "success": True, "platform": "hubspot"}
        except httpx.HTTPStatusError as exc:
            logger.error(
                "HubSpot create_contact failed (HTTP %s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return {
                "id": None,
                "success": False,
                "error": exc.response.text,
                "platform": "hubspot",
            }
        except httpx.HTTPError as exc:
            logger.error("HubSpot create_contact network error: %s", str(exc))
            return {
                "id": None,
                "success": False,
                "error": str(exc),
                "platform": "hubspot",
            }

    async def create_deal(
        self, outcome_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a Deal in HubSpot from outcome data.

        Returns dict with HubSpot deal ID and success status.
        """
        properties: dict[str, Any] = {
            "dealname": outcome_data.get("name", "Foresignal Deal"),
            "dealstage": _map_closed_status_to_dealstage(
                outcome_data.get("closed_status")
            ),
            "amount": str(float(outcome_data.get("opportunity_value", 0) or 0)),
            "pipeline": "default",
            "description": (
                f"Created via Foresignal. Signal ID: {outcome_data.get('signal_id', 'N/A')}"
            ),
        }

        if outcome_data.get("close_date"):
            properties["closedate"] = outcome_data["close_date"]

        # Remove empty values
        properties = {k: v for k, v in properties.items() if v}

        payload: dict[str, Any] = {"properties": properties}

        try:
            response = await self._client.post(
                "/crm/v3/objects/deals", json=payload
            )
            response.raise_for_status()
            data = response.json()
            deal_id: str = data.get("id", "")
            logger.info("Created HubSpot Deal: %s", deal_id)
            return {"id": deal_id, "success": True, "platform": "hubspot"}
        except httpx.HTTPStatusError as exc:
            logger.error(
                "HubSpot create_deal failed (HTTP %s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return {
                "id": None,
                "success": False,
                "error": exc.response.text,
                "platform": "hubspot",
            }
        except httpx.HTTPError as exc:
            logger.error("HubSpot create_deal network error: %s", str(exc))
            return {
                "id": None,
                "success": False,
                "error": str(exc),
                "platform": "hubspot",
            }

    async def get_deal_updates(
        self, since_timestamp: str
    ) -> list[dict[str, Any]]:
        """Query HubSpot for deals modified since a given timestamp.

        Args:
            since_timestamp: ISO 8601 datetime string (e.g. '2024-01-15T00:00:00Z').

        Returns list of updated deal dicts.
        """
        # HubSpot uses millisecond epoch for filter values
        from datetime import datetime, timezone

        try:
            dt = datetime.fromisoformat(since_timestamp.replace("Z", "+00:00"))
            epoch_ms = int(dt.timestamp() * 1000)
        except (ValueError, AttributeError):
            logger.error("Invalid since_timestamp format: %s", since_timestamp)
            return []

        payload: dict[str, Any] = {
            "filterGroups": [
                {
                    "filters": [
                        {
                            "propertyName": "hs_lastmodifieddate",
                            "operator": "GTE",
                            "value": str(epoch_ms),
                        }
                    ]
                }
            ],
            "properties": [
                "dealname",
                "dealstage",
                "amount",
                "closedate",
                "hs_lastmodifieddate",
            ],
            "limit": 100,
            "sorts": [
                {
                    "propertyName": "hs_lastmodifieddate",
                    "direction": "DESCENDING",
                }
            ],
        }

        try:
            response = await self._client.post(
                "/crm/v3/objects/deals/search", json=payload
            )
            response.raise_for_status()
            data = response.json()
            results: list[dict[str, Any]] = data.get("results", [])
            logger.info(
                "Fetched %d updated HubSpot deals since %s",
                len(results),
                since_timestamp,
            )
            return [
                {
                    "crm_opportunity_id": result["id"],
                    "name": result.get("properties", {}).get("dealname"),
                    "stage": result.get("properties", {}).get("dealstage"),
                    "amount": result.get("properties", {}).get("amount"),
                    "close_date": result.get("properties", {}).get("closedate"),
                    "last_modified": result.get("properties", {}).get(
                        "hs_lastmodifieddate"
                    ),
                }
                for result in results
            ]
        except httpx.HTTPStatusError as exc:
            logger.error(
                "HubSpot get_deal_updates failed (HTTP %s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return []
        except httpx.HTTPError as exc:
            logger.error(
                "HubSpot get_deal_updates network error: %s", str(exc)
            )
            return []


def _map_closed_status_to_dealstage(closed_status: str | None) -> str:
    """Map internal closed_status enum to HubSpot deal stage ID."""
    mapping: dict[str, str] = {
        "open": "appointmentscheduled",
        "won": "closedwon",
        "lost": "closedlost",
    }
    return mapping.get(closed_status or "", "appointmentscheduled")
