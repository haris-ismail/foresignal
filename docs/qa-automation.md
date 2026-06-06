# QA Automation Guide

This guide explains how to validate Foresignal credentials, platform health, and the integration scope without exposing secrets.

## What The QA Script Tests

Run from the repository root:

```bash
PYTHONPATH=backend ./venv/bin/python backend/scripts/qa_check_integrations.py
```

This default mode checks that configuration can load and required environment variables are present. It does not call external APIs.

For live credential checks:

```bash
PYTHONPATH=backend ./venv/bin/python backend/scripts/qa_check_integrations.py --online
```

For CI-friendly output:

```bash
PYTHONPATH=backend ./venv/bin/python backend/scripts/qa_check_integrations.py --online --json
```

Exit behavior:

| Status | Meaning |
|--------|---------|
| `PASS` | The check completed successfully. |
| `FAIL` | A required config or live credential check failed. The script exits with code `1`. |
| `WARN` | The check was partially successful or found a likely placeholder/masked value. Review before production. |
| `SKIP` | The check cannot run in the current mode or needs an OAuth/browser flow. |

The script never prints secret values. It only prints key names and high-level failure details.

## Live Check Coverage

| Area | Check | Notes |
|------|-------|-------|
| PostgreSQL | Connects with `DATABASE_URL` and runs `SELECT 1`. | Requires database running locally or in Docker. |
| Redis | Connects with `REDIS_URL` and sends `PING`. | Requires Redis running locally or in Docker. |
| Claude | Uses `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL` for a tiny completion. | Confirms key, model access, and SDK path. |
| Reddit | Uses client credentials grant with `REDDIT_CLIENT_ID` and `REDDIT_CLIENT_SECRET`. | Confirms Reddit API app credentials. |
| Neo4j | Uses `NEO4J_URI`, username, and password through the Neo4j driver if installed. | If Neo4j is not running, this will fail. |
| Temporal | Opens a TCP connection to `TEMPORAL_ADDRESS`. | API key validation needs a real Temporal Cloud target and TLS setup. |
| Apify | Calls `GET https://api.apify.com/v2/users/me`. | Apify documents this endpoint for account credential verification. |
| Cohere | Calls `POST https://api.cohere.com/v1/check-api-key`. | Cohere documents this endpoint specifically for API key validation. |
| Calendly | Validates env presence only. | Client ID/secret require OAuth authorization-code flow or a PAT for live API calls. |
| LangSmith | Calls the LangSmith API with `x-api-key`. | Used to confirm tracing/evaluation key access. |
| Mem0 | Calls the v2 memory listing endpoint with token auth. | Non-write validation for memory API access. |
| Braintrust | Calls `GET https://api.braintrust.dev/v1/project`. | Braintrust documents bearer auth against this endpoint. |
| Backend | Calls `${API_URL}/health`. | Start the backend before expecting this to pass. |

When running the script from your terminal while `.env` contains Docker service
hostnames, the script automatically falls back to local Docker Compose ports:

| Service URL in `.env` | Host fallback used by QA |
|-----------------------|--------------------------|
| `postgres:5432` | `127.0.0.1:${POSTGRES_HOST_PORT:-55432}` |
| `redis:6379` | `127.0.0.1:${REDIS_HOST_PORT:-6380}` |

Optional services such as Neo4j and Temporal are reported as `SKIP` when they
point to localhost but are not running. Those features stay visible as
Coming Soon in the app until the service is configured.

Credential failures are real authentication problems:

| Result | Meaning |
|--------|---------|
| `Claude API` 401 | `ANTHROPIC_API_KEY` is invalid, revoked, expired, or copied with extra characters. |
| `LangSmith API` 403 | `LANGCHAIN_API_KEY` is invalid for LangSmith, lacks access, or belongs to a different workspace/project. |
| `Reddit config` WARN | Reddit keys still look like placeholders; Reddit ingestion will remain unavailable. |

References used for endpoint selection:

- Apify documents `GET /v2/users/me` for API credential/account verification: https://docs.apify.com/api/v2/getting-started
- Cohere documents `POST /v1/check-api-key` for checking API keys: https://docs.cohere.com/reference/check-api-key
- Braintrust documents bearer authentication and `GET /v1/project`: https://www.braintrust.dev/docs/reference/api/Functions
- Mem0 documents token authentication and `POST /v2/memories`: https://docs.mem0.ai/api-reference/memory/get-memories
- Calendly documents that API access needs a PAT or OAuth application: https://calendly.com/help/calendly-api-overview

## How To Test The Platform End To End

1. Install backend dependencies:

```bash
./venv/bin/pip install -r backend/requirements.txt
```

2. Start infrastructure:

```bash
docker compose up postgres redis
```

3. Run migrations:

```bash
cd backend
PYTHONPATH=. ../venv/bin/alembic upgrade head
cd ..
```

4. Start the backend:

```bash
PYTHONPATH=backend ./venv/bin/uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

5. In another terminal, run online QA:

```bash
PYTHONPATH=backend ./venv/bin/python backend/scripts/qa_check_integrations.py --online
```

6. Start the frontend:

```bash
cd frontend
npm run dev -- --host 0.0.0.0 --port 3000
```

7. Manually verify core user flows:

| Flow | What to verify |
|------|----------------|
| Signup/login | A user can create an account and receive an access token. |
| Dashboard | Dashboard loads without API errors. |
| Signals | Signals list loads, filters work, and signal details open. |
| Scoring | A signal can be scored through the agent pipeline. |
| Engagement | A draft comment/message can be generated and reviewed. |
| CRM integrations | HubSpot/Salesforce connection forms persist status and sync actions trigger. |
| Billing | Plan and usage UI loads with expected limits. |
| Settings/team | Organization settings and team membership endpoints work for admin users. |

## Feature Scope Summary

Foresignal is an AI community intent revenue engine. It monitors community signals, enriches context, classifies buying intent, scores prospects, recommends engagement, and ties activity back to revenue outcomes.

| Feature | Short description |
|---------|-------------------|
| Claude AI agent | Classifies intent and generates non-spammy outreach drafts. |
| PostgreSQL + pgvector | Stores users, organizations, signals, scores, engagements, and vector-ready signal data. |
| Redis + Celery | Runs background ingestion, scoring, and engagement jobs. |
| Reddit integration | Pulls community posts/comments for intent monitoring. |
| Neo4j | Intended graph layer for prospect, company, tool, and interaction relationships. |
| Temporal | Intended durable workflow layer for multi-step ingestion and outreach processes. |
| Apify | Intended enrichment layer for web and social research jobs. |
| Calendly | Intended scheduling layer for booked meetings and webhook attribution. |
| LangSmith | Agent tracing and debugging for LangGraph/LLM runs. |
| Mem0 | Long-term account/prospect memory for repeated interactions. |
| Cohere | Semantic matching, embeddings, and reranking support. |
| Braintrust | Prompt, agent, and quality regression evaluation. |
