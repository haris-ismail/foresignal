# Foresignal Product And Architecture Guide

## 1. Product Analysis

Foresignal is an AI Community Intent Revenue Engine: it detects buying intent in public communities before prospects visit the website, scores the signal, drafts guarded engagement, and attributes downstream revenue to the originating post.

Current state:
- Backend has a real FastAPI, SQLAlchemy, Alembic, Celery, Redis, pgvector, LangGraph, auth, CRM sync, scoring, engagement, analytics, and billing surface.
- Frontend is a React/Vite app with authenticated routes for dashboard, signals, engagement, intelligence, playbooks, network, analytics, integrations, team, billing, and settings.
- Claude’s partial market-intelligence layer added signal intelligence, playbooks, prospect memory, warm paths, reputation capital, and credential-gated integrations.

Issues fixed:
- Broken Alembic chain from `002_market_intelligence_layer` to the wrong revision ID.
- Frontend ES2020 build failure from `String.replaceAll`.
- Docker setup requiring manual migration/seed steps.
- Duplicate `signal_intelligence` and `signal_scores` writes during rescoring.
- Missing typed API contracts for the new market-intelligence endpoints.

Opportunities:
- Explainable scoring with source receipts counters opaque intent platforms.
- Counter-signal suppression prevents outreach to people who already bought, opted out, or show poor fit.
- Reputation capital protects community accounts from over-automation.
- Warm-intro graph and long-term memory become premium features when Neo4j/Mem0 are configured.

## 2. Competitor Insights

Key players:
- Common Room: community/member intelligence, signal library, account activity.
- Clay: enrichment waterfalls, AI personalization, data workflow automation.
- Apollo.io: contact database, sequencing, enrichment, sales engagement.
- Warmly.ai: website visitor identification and warm outbound.
- 6sense/Demandbase: enterprise ABM, account intent, predictive scoring.
- UserGems: job-change and champion-movement signals.
- 11x.ai, Artisan, Amplemarket: AI SDR/autonomous outbound.
- Gong/Clari: revenue intelligence and attribution UX benchmarks.

Table stakes:
- Multi-source signal ingestion, ICP scoring, CRM sync, human approval, analytics, role-based access, and explainable dashboarding.

Differentiation:
- Community-intent-first workflow instead of website-visitor-first tracking.
- Exact post receipts attached to score, message, and revenue attribution.
- Counter-signal detection and reputation-aware throttling.
- Playbooks that combine trigger, condition, guardrail, and action sequence.
- Credential-gated advanced capabilities that degrade gracefully until keys are supplied.

## 3. Improved Product Design

Implemented:
- Signal intelligence fields: buying-stage v2, counter-signal type, hijack opportunity, competitor mentions, source receipts, and citation hints.
- Intelligence dashboard: pre-visit feed, buying-stage mix, competitor mentions, counter-signals, and hijack openings.
- Playbooks: competitor hijack, counter-signal suppression, and pre-visit hot-account default workflows.
- Network: prospects, cached warm paths, local prospect memory, and Coming Soon state for Neo4j/Mem0.
- Integration matrix: shows active vs credential-gated capabilities and required env keys.
- Ember visual system: heat-oriented coral/amber/cool palette, dark-mode tokens, and Coming Soon surfaces.

Coming Soon when credentials are configured:
- Neo4j warm-intro graph.
- Mem0 long-term prospect memory.
- Temporal durable outreach workflows.
- Apify enrichment jobs.
- Cohere semantic search/rerank.
- Calendly meeting links and attribution.
- LangSmith traces.
- Braintrust pre-send eval gate.

## 4. System Architecture

Service breakdown:
- Frontend: React + Vite on port `3000`, talks to backend via `/api/v1`.
- Backend: FastAPI on `0.0.0.0:8000`, owns auth, APIs, agents, scoring, engagement, and integrations.
- Database: Postgres 16 with pgvector, migrations managed by Alembic.
- Redis: cache/queue broker for Celery.
- Celery worker/beat: background ingestion, scoring, engagement, and learning tasks.

Core data flow:
- Ingest community signal.
- Research and classify through LangGraph agents.
- Score with ICP, authority, intent, urgency, and revenue components.
- Persist `SignalScore` plus `SignalIntelligence` receipts.
- Recommend engagement with frequency and reputation guardrails.
- Generate cite-the-post draft and optionally pass Braintrust evaluation.
- Attribute outcomes back to the originating signal URL.

## 5. Docker Setup

Docker Compose services:
- `postgres`: `pgvector/pgvector:pg16`, healthchecked with `pg_isready`.
- `redis`: Redis 7 Alpine, healthchecked with `redis-cli ping`.
- `backend`: builds `backend/Dockerfile`, uses `.env` at runtime, waits for DB, runs migrations, optionally seeds demo data, starts Uvicorn on `0.0.0.0`.
- `celery_worker`: runs Celery worker.
- `celery_beat`: runs periodic task scheduler.
- `frontend`: builds `frontend/Dockerfile`, starts Vite on `0.0.0.0`.

Security:
- `.env` is runtime-only.
- Secrets are not copied into Docker images.
- `.env.example` contains placeholder values and local development defaults only.

## 6. Database Initialization

Migration strategy:
- `001_initial` creates the core product schema and pgvector extension.
- `002_market_intelligence_layer` creates intelligence, playbook, reputation, memory, and warm-path tables and adds `signal_scores.explainability`.
- Backend entrypoint runs `alembic upgrade head` on container startup after DB readiness.

Seeding strategy:
- `backend/scripts/seed_demo_data.py` creates the Acme demo workspace, user, signals, scores, engagements, revenue outcomes, and market-intelligence records.
- Seeding is idempotent for the market layer and can upgrade existing demo workspaces.
- Demo login: `demo@foresignal.io` / `demo1234`.

## 7. Testing Strategy

Automated coverage:
- Unit tests for fallback classification, integration status shape, and cite-the-post guardrail.
- API contract tests for integrations status, intelligence overview, receipts, playbooks, network overview, and health response.
- Frontend production build via `npm run build`.
- Backend syntax/import check via `python -m compileall`.
- Alembic revision resolution via `alembic heads`.

Recommended pre-deploy commands:

```bash
PYTHONPATH=backend ./venv/bin/python -m compileall -q backend/app backend/scripts/seed_demo_data.py
cd backend && ../venv/bin/python -m alembic heads
PYTHONPATH=backend ./venv/bin/python -m pytest backend/tests/test_market_intelligence.py
cd frontend && npm run build
```

## 8. Deployment Guide

Remote machine deployment:
1. Install Docker and Docker Compose.
2. Copy the repository to the server.
3. Create `.env` from `.env.example` and replace placeholders.
4. Set a strong `SECRET_KEY`.
5. Keep `SEED_DEMO_DATA=true` for demo/investor environments; set it to `false` for production.
6. Run `docker compose up --build -d`.
7. Check `docker compose ps` and `docker compose logs backend`.
8. Visit `http://<host>:3000` and API health at `http://<host>:8000/health`.

Production considerations:
- Put frontend/backend behind TLS and a reverse proxy.
- Restrict public Postgres/Redis ports or remove host port mappings.
- Rotate all third-party keys outside source control.
- Configure real CORS origins.
- Add persistent backups for Postgres volume.
- Use managed Postgres/Redis for production if possible.
- Add monitoring for API health, Celery queue depth, failed playbook runs, and integration credential status.
