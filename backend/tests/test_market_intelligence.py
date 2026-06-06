from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.agents.message_agent import validate_cite_the_post_guardrail
from app.integrations.status import get_integration_status_dict
from app import main as main_module
from app.api.v1 import intelligence as intelligence_router
from app.api.v1 import integrations_status as integrations_router
from app.api.v1 import network as network_router
from app.api.v1 import playbooks as playbooks_router
from app.services.intelligence_service import classify_content


def test_classify_content_detects_stage_counter_signal_and_receipts():
    result = classify_content(
        "We already bought Apollo but are looking for a Clay alternative because data quality is painful.",
        "https://reddit.com/r/sales/comments/example",
    )

    assert result["buying_stage_v2"] in {"post_purchase", "vendor_evaluating"}
    assert result["counter_signal_type"] == "already_purchased_competitor"
    assert "apollo" in result["competitor_mentions"]
    assert result["receipts"]["items"][0]["evidence_url"].startswith("https://")
    assert result["suggested_citation"]


def test_integration_status_marks_placeholder_credentials_as_coming_soon():
    status = get_integration_status_dict()

    assert status["summary"]["total_count"] >= 8
    assert "integrations" in status
    assert any(item["key"] == "neo4j" for item in status["integrations"])
    assert all("required_env" in item for item in status["integrations"])


@pytest.mark.asyncio
async def test_cite_the_post_guardrail_blocks_generic_message(monkeypatch):
    monkeypatch.setattr("app.integrations.braintrust_client.settings.BRAINTRUST_API_KEY", "")

    result = await validate_cite_the_post_guardrail(
        "This sounds interesting. Would a quick call help?",
        signal_content="Our SDR team spends too much time manually scanning Reddit for prospects.",
        source_url="https://reddit.com/r/sales/comments/example",
        action_type="comment",
        required_citation="manually scanning Reddit",
    )

    assert result["passed"] is False
    assert result["citation_detected"] is False


@pytest.mark.asyncio
async def test_market_intelligence_api_contracts(monkeypatch):
    user = SimpleNamespace(id=uuid4(), org_id=uuid4(), role=SimpleNamespace(value="owner"))

    async def fake_market_overview(db, org_id):
        return {
            "generated_at": "2026-04-23T00:00:00+00:00",
            "summary": {
                "signals_analyzed": 1,
                "pre_visit_count": 1,
                "counter_signal_count": 0,
                "hijack_opportunity_count": 0,
                "configured_integrations": 0,
            },
            "buying_stage_breakdown": [{"stage": "problem_aware", "count": 1}],
            "competitor_mentions": [],
            "pre_visit_feed": [],
            "counter_signals": [],
            "hijack_opportunities": [],
        }

    async def fake_signal_receipts(db, org_id, limit):
        return []

    async def fake_playbooks(db, current_user):
        return []

    async def fake_network_overview(db, org_id):
        return {
            "neo4j_configured": False,
            "prospects": [],
            "warm_paths": [],
            "coming_soon": "Add Neo4j credentials.",
        }

    monkeypatch.setattr(
        intelligence_router,
        "get_market_overview",
        fake_market_overview,
    )
    monkeypatch.setattr(
        intelligence_router,
        "list_signal_receipts",
        fake_signal_receipts,
    )
    monkeypatch.setattr(
        playbooks_router,
        "list_playbooks",
        fake_playbooks,
    )
    monkeypatch.setattr(
        network_router,
        "get_network_overview",
        fake_network_overview,
    )

    integrations = await integrations_router.integration_status(current_user=user)
    assert "integrations" in integrations

    overview = await intelligence_router.intelligence_overview(db=None, current_user=user)
    assert overview["summary"]["signals_analyzed"] == 1

    receipts = await intelligence_router.signal_receipts(limit=20, db=None, current_user=user)
    assert receipts == {"items": []}

    playbooks = await playbooks_router.get_playbooks(db=None, current_user=user)
    assert playbooks == {"items": []}

    network = await network_router.network_overview(db=None, current_user=user)
    assert network["neo4j_configured"] is False


@pytest.mark.asyncio
async def test_health_endpoint_contract(monkeypatch):
    class DummySession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return None

        async def execute(self, statement):
            return None

    class DummyRedis:
        async def ping(self):
            return True

    monkeypatch.setattr(main_module, "async_session_factory", lambda: DummySession())

    async def fake_redis():
        return DummyRedis()

    monkeypatch.setattr(main_module, "_get_redis", fake_redis)

    response = await main_module.health_check()

    assert response.status_code == 200
    assert response.body
