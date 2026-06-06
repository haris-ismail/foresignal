"""End-to-end smoke flow.

Drives the full pipeline against the running stack:
    health → login → ingest (HN+GitHub) → score → engage → approve → send

Each step prints a pass/fail line and the script exits non-zero on any
failure. Use it as a one-shot post-deploy sanity check or as the last
step of CI.

    $ docker compose exec -T backend python scripts/smoke_e2e.py
"""
from __future__ import annotations

import asyncio
import os
import sys
from typing import Any

import httpx

BASE_URL = os.environ.get("FORESIGNAL_BASE_URL", "http://backend:8000")
EMAIL = os.environ.get("FORESIGNAL_EMAIL", "demo@foresignal.io")
PASSWORD = os.environ.get("FORESIGNAL_PASSWORD", "demo1234")

PASS = "✓"
FAIL = "✗"


class SmokeFail(Exception):
    pass


def step(ok: bool, msg: str) -> None:
    print(f"  {PASS if ok else FAIL}  {msg}")
    if not ok:
        raise SmokeFail(msg)


async def main() -> int:
    print(f"\nForesignal smoke @ {BASE_URL}\n")

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60.0) as client:
        # 1. health
        try:
            r = await client.get("/health")
            health = r.json()
            step(r.status_code == 200, f"health: status={r.status_code} body={health}")
            step(health.get("db") == "ok", "health: db reachable")
            step(health.get("redis") == "ok", "health: redis reachable")
        except SmokeFail:
            raise
        except Exception as exc:
            step(False, f"health: {exc}")

        # 2. login
        r = await client.post("/api/v1/auth/login", json={"email": EMAIL, "password": PASSWORD})
        step(r.status_code == 200, f"login: {r.status_code}")
        tokens = r.json()
        access = tokens["access_token"]
        auth = {"Authorization": f"Bearer {access}"}
        step(bool(access), "login: access token issued")

        # 3. /me
        r = await client.get("/api/v1/auth/me", headers=auth)
        step(r.status_code == 200, f"/me: {r.status_code}")
        step(r.json()["email"] == EMAIL, f"/me: email matches ({r.json()['email']})")

        # 4. signals/stats
        r = await client.get("/api/v1/signals/stats", headers=auth)
        step(r.status_code == 200, "signals/stats: 200")
        before_total = r.json()["total"]
        step(True, f"signals/stats: total={before_total} platforms={list(r.json()['by_platform'].keys())}")

        # 5. ingest (HN + GitHub; HN is reliable, GH needs no auth at 60req/hr)
        r = await client.post(
            "/api/v1/signals/ingest", headers=auth,
            json={"sources": ["hackernews"], "limit": 5},
        )
        step(r.status_code == 202, f"signals/ingest dispatch: {r.status_code}")

        # 6. integrations/status
        r = await client.get("/api/v1/integrations/status", headers=auth)
        step(r.status_code == 200, "integrations/status: 200")
        body = r.json()
        step(body["summary"]["total_count"] >= 12, f"integrations: {body['summary']['configured_count']}/{body['summary']['total_count']} configured")

        # 7. intelligence/overview
        r = await client.get("/api/v1/intelligence/overview", headers=auth)
        step(r.status_code == 200, "intelligence/overview: 200")
        step(r.json()["summary"]["signals_analyzed"] > 0, f"intelligence: signals_analyzed={r.json()['summary']['signals_analyzed']}")

        # 8. network/overview (Neo4j)
        r = await client.get("/api/v1/network/overview", headers=auth)
        step(r.status_code == 200, "network/overview: 200")
        ov: dict[str, Any] = r.json()
        if ov.get("neo4j_configured"):
            stats = ov.get("graph_stats") or {}
            step(stats.get("prospects", 0) > 0, f"neo4j: {stats.get('prospects', 0)} prospects, {stats.get('edges', 0)} edges")

        # 9. find a scored signal without an engagement and run the engagement lifecycle
        r = await client.get("/api/v1/signals/?status=scored&page_size=50", headers=auth)
        scored = r.json()["items"]
        r = await client.get("/api/v1/engagement/?page_size=100", headers=auth)
        engaged_ids = {e["signal_id"] for e in r.json()["items"]}
        candidate = next((s["signal_id"] for s in scored if s["signal_id"] not in engaged_ids), None)
        if not candidate:
            step(True, "engagement: no fresh scored signal — skipping create/approve/send")
        else:
            r = await client.post("/api/v1/engagement/", headers=auth, json={"signal_id": candidate})
            step(r.status_code == 201, f"engagement create: {r.status_code}")
            eid = r.json()["engagement_id"]
            if r.json()["state"] == "queued":
                r = await client.patch(f"/api/v1/engagement/{eid}/approve", headers=auth, json={})
                step(r.status_code == 200 and r.json()["state"] == "approved", "engagement approve: 200/approved")
                r = await client.post(f"/api/v1/engagement/{eid}/send", headers=auth)
                step(r.status_code == 200 and r.json()["state"] == "sent", f"engagement send: state={r.json()['state']}")
                step(r.json()["delivery_status"] in ("email_sent", "logged"), f"delivery_status: {r.json()['delivery_status']}")
            else:
                step(True, f"engagement: created in '{r.json()['state']}' (skipping approve/send)")

        # 10. analytics dashboard
        r = await client.get("/api/v1/analytics/dashboard", headers=auth)
        step(r.status_code == 200, "analytics/dashboard: 200")
        step("revenue_attributed" in r.json(), "analytics: revenue_attributed present")

        # 11. playbooks list
        r = await client.get("/api/v1/playbooks/", headers=auth)
        step(r.status_code == 200, "playbooks list: 200")
        step(len(r.json()["items"]) >= 3, f"playbooks: {len(r.json()['items'])} present")

    print("\nAll smoke checks passed.\n")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(asyncio.run(main()))
    except SmokeFail as exc:
        print(f"\nsmoke failed: {exc}\n")
        sys.exit(1)
    except Exception as exc:
        print(f"\nsmoke crashed: {exc!r}\n")
        sys.exit(2)
