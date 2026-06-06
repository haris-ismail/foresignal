"""Salesforce CRM integration client using REST API v58.0."""

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)

SALESFORCE_API_VERSION = "v58.0"


class SalesforceClient:
    """Async client for Salesforce REST API interactions."""

    def __init__(self, access_token: str, instance_url: str) -> None:
        self.access_token = access_token
        self.instance_url = instance_url.rstrip("/")
        self.base_url = f"{self.instance_url}/services/data/{SALESFORCE_API_VERSION}"
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.access_token}",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    async def close(self) -> None:
        """Close the underlying HTTP client."""
        await self._client.aclose()

    async def create_lead(
        self, signal_data: dict[str, Any], prospect_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Create a Lead in Salesforce from signal + prospect data.

        Returns dict with Salesforce Lead ID and success status.
        """
        # Build description from signal metadata
        description_parts: list[str] = [
            f"Signal Source: {signal_data.get('platform', 'unknown')}",
            f"Signal URL: {signal_data.get('url', 'N/A')}",
            f"Signal Content: {signal_data.get('content', '')[:500]}",
            f"Signal Score: {signal_data.get('score', 'N/A')}",
            f"Detected At: {signal_data.get('created_at', 'N/A')}",
        ]
        description = "\n".join(description_parts)

        payload: dict[str, Any] = {
            "FirstName": prospect_data.get("first_name", ""),
            "LastName": prospect_data.get("last_name", prospect_data.get("author_handle", "Unknown")),
            "Company": prospect_data.get("company", "Unknown"),
            "Email": prospect_data.get("email", ""),
            "Title": prospect_data.get("title", ""),
            "Description": description,
            "LeadSource": f"Foresignal - {signal_data.get('platform', 'unknown').capitalize()}",
            "Website": prospect_data.get("domain", ""),
        }

        # Remove empty string values to avoid Salesforce validation errors
        payload = {k: v for k, v in payload.items() if v}
        # LastName and Company are required
        if "LastName" not in payload:
            payload["LastName"] = "Unknown"
        if "Company" not in payload:
            payload["Company"] = "Unknown"

        try:
            response = await self._client.post("/sobjects/Lead", json=payload)
            response.raise_for_status()
            data = response.json()
            lead_id: str = data.get("id", "")
            logger.info("Created Salesforce Lead: %s", lead_id)
            return {"id": lead_id, "success": True, "platform": "salesforce"}
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Salesforce create_lead failed (HTTP %s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return {"id": None, "success": False, "error": exc.response.text, "platform": "salesforce"}
        except httpx.HTTPError as exc:
            logger.error("Salesforce create_lead network error: %s", str(exc))
            return {"id": None, "success": False, "error": str(exc), "platform": "salesforce"}

    async def create_opportunity(
        self, outcome_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Create an Opportunity in Salesforce from outcome data.

        Returns dict with Salesforce Opportunity ID and success status.
        """
        payload: dict[str, Any] = {
            "Name": outcome_data.get("name", "Foresignal Opportunity"),
            "StageName": _map_closed_status_to_stage(outcome_data.get("closed_status")),
            "Amount": float(outcome_data.get("opportunity_value", 0) or 0),
            "CloseDate": outcome_data.get("close_date", None),
            "Description": f"Created via Foresignal. Signal ID: {outcome_data.get('signal_id', 'N/A')}",
        }

        # AccountId is optional but include if available
        if outcome_data.get("account_id"):
            payload["AccountId"] = outcome_data["account_id"]

        # Remove None values
        payload = {k: v for k, v in payload.items() if v is not None}

        try:
            response = await self._client.post("/sobjects/Opportunity", json=payload)
            response.raise_for_status()
            data = response.json()
            opportunity_id: str = data.get("id", "")
            logger.info("Created Salesforce Opportunity: %s", opportunity_id)
            return {"id": opportunity_id, "success": True, "platform": "salesforce"}
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Salesforce create_opportunity failed (HTTP %s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return {"id": None, "success": False, "error": exc.response.text, "platform": "salesforce"}
        except httpx.HTTPError as exc:
            logger.error("Salesforce create_opportunity network error: %s", str(exc))
            return {"id": None, "success": False, "error": str(exc), "platform": "salesforce"}

    async def get_opportunity_updates(
        self, since_timestamp: str
    ) -> list[dict[str, Any]]:
        """Query Salesforce for opportunities modified since a given timestamp.

        Args:
            since_timestamp: ISO 8601 datetime string (e.g. '2024-01-15T00:00:00Z').

        Returns list of updated opportunity dicts.
        """
        soql = (
            "SELECT Id, Name, StageName, Amount, CloseDate, LastModifiedDate "
            f"FROM Opportunity WHERE LastModifiedDate > {since_timestamp} "
            "ORDER BY LastModifiedDate DESC LIMIT 200"
        )

        try:
            response = await self._client.get("/query", params={"q": soql})
            response.raise_for_status()
            data = response.json()
            records: list[dict[str, Any]] = data.get("records", [])
            logger.info(
                "Fetched %d updated Salesforce opportunities since %s",
                len(records),
                since_timestamp,
            )
            return [
                {
                    "crm_opportunity_id": record["Id"],
                    "name": record.get("Name"),
                    "stage": record.get("StageName"),
                    "amount": record.get("Amount"),
                    "close_date": record.get("CloseDate"),
                    "last_modified": record.get("LastModifiedDate"),
                }
                for record in records
            ]
        except httpx.HTTPStatusError as exc:
            logger.error(
                "Salesforce get_opportunity_updates failed (HTTP %s): %s",
                exc.response.status_code,
                exc.response.text,
            )
            return []
        except httpx.HTTPError as exc:
            logger.error(
                "Salesforce get_opportunity_updates network error: %s", str(exc)
            )
            return []


def _map_closed_status_to_stage(closed_status: str | None) -> str:
    """Map internal closed_status enum to Salesforce stage name."""
    mapping: dict[str, str] = {
        "open": "Prospecting",
        "won": "Closed Won",
        "lost": "Closed Lost",
    }
    return mapping.get(closed_status or "", "Prospecting")
