# Foresignal

For Demo view this video..

https://github.com/user-attachments/assets/0924dff8-0635-4741-8dbb-f6bd41502c73



> **Detect buying intent in public community conversations — *before* the prospect ever visits your website.**

Foresignal is an **AI intent-recognition platform** for B2B revenue teams. It listens to public community conversations (HackerNews, GitHub issues, Reddit), uses LLM agents to recognize *buying intent*, scores each conversation with an explainable model, drafts a guarded, non-salesy outreach message, routes it to a human for approval, and attributes any resulting meeting or deal back to the original post.

Most "intent" tools can only react once a prospect lands on your website. **Foresignal acts upstream of the website** — on the intent that surfaces in the open, days or weeks earlier.

```
ingest community signals → recognize & classify intent (LLM) → score (explainable, 5-factor)
   → draft guarded outreach → human approves → attribute revenue → learn from outcomes
```

---

## Table of Contents

- [Why Foresignal](#why-foresignal)
- [Core Principles](#core-principles)
- [How It Works (End to End)](#how-it-works-end-to-end)
- [Features & How They Work](#features--how-they-work)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Quick Start (Docker)](#quick-start-docker)
- [Local Development (without Docker)](#local-development-without-docker)
- [Configuration](#configuration)
- [The Operator Journey](#the-operator-journey)
- [API Overview](#api-overview)
- [Data Model](#data-model)
- [Integrations](#integrations)
- [Project Structure](#project-structure)
- [Further Reading](#further-reading)

---

## Why Foresignal

A buyer complaining about a competitor on HackerNews, or filing a frustrated GitHub issue, or asking "what do people use instead of X?" on Reddit is showing **high intent in public** — long before they fill out a form on your site. Foresignal's wedge is acting on that **community-intent-first** signal.

It turns a stranger's offhand comment into a **scored, explainable, human-approved** outreach opportunity, and then closes the loop by attributing booked meetings and closed revenue back to the exact thread that started it.

---

## Core Principles

These three ideas run through the entire codebase and are preserved in every feature:

| Principle | What it means in practice |
|---|---|
| **🔍 Explainability** | Every score carries a `feature_snapshot` and `explainability` receipts — the exact quotes from the source post that justify the classification. No black boxes. |
| **🙋 Human-in-the-loop** | The AI *drafts*; a human *approves*. Nothing is auto-sent. The engagement state machine forces an explicit `approved` step, and high-intent DMs route to a human-review queue. |
| **🛟 Graceful degradation** | Every external integration is gated by an `is_configured()` check. A missing API key never crashes the app — the feature shows "Coming Soon" and a safe fallback runs (e.g. local SMTP/Mailpit when SendGrid is absent). |

---

## How It Works (End to End)

The full lifecycle, from a stranger's HackerNews comment to attributed revenue and a learning update:

```mermaid
sequenceDiagram
    autonumber
    participant SRC as Community (HN / GitHub / Reddit)
    participant Beat as Celery Beat
    participant Worker as Celery Worker
    participant Graph as LangGraph agents
    participant LLM as Claude
    participant DB as PostgreSQL
    participant UI as React UI
    participant Rep as Sales Rep
    participant Cal as Calendly / CRM

    Beat->>Worker: every 15m — ingest signals
    Worker->>SRC: fetch posts/issues/threads (keyword-filtered)
    SRC-->>Worker: raw signals
    Worker->>DB: dedup + INSERT signal (status=new)
    Beat->>Worker: every 20m — score new signals
    Worker->>Graph: run_agent_pipeline(signal)
    Graph->>LLM: classify intent (strict JSON + receipts)
    LLM-->>Graph: intent + buying stage + suggested citation
    Graph->>DB: SignalScore + SignalIntelligence (status=scored)
    Rep->>UI: review scored feed + receipts
    UI->>DB: create engagement (AI drafts message, queued)
    Rep->>UI: approve / edit / send
    Cal->>UI: webhook invitee.created (HMAC-verified)
    UI->>DB: RevenueOutcome (meeting → opportunity → closed)
    Note over Beat,DB: daily 02:00 — learning agent re-weights scoring from closed deals
```

Two **Celery Beat** ticks (ingest @15m, score @20m) make the system run autonomously. Everything after "review scored feed" is human-driven through the UI.

---

## Features & How They Work

### 1. 📡 Signal Ingestion
**What:** Pulls buying-intent conversations from public communities and stores them as deduplicated `signals`.

**How:** A Celery Beat task (`schedule_ingestion_for_all_orgs`, every 15 min) dispatches `run_signal_ingestion` per organization that has configured sources in its ICP. Three source clients run:
- **HackerNews** (`integrations/hackernews.py`) — hits the public Firebase API (top/new/ask stories → items), keyword-filters titles + text, expands top comments. No auth, no rate limit.
- **GitHub Issues** (`integrations/github.py`) — pulls recent issues from configured `owner/name` repos (filtering out PRs), keyword-filters, expands comments. Optional `GITHUB_TOKEN` raises the rate limit from 60 → 5000 req/hr.
- **Reddit** (`integrations/reddit.py`) — tries Reddit's public JSON, falls back to the free PullPush API when blocked.

Each item is deduplicated by `dedup_hash = sha256("{platform}:{url}")`, inserted as a `Signal` (status `new`), and a `Prospect` is upserted with a deterministic `uuid5` so downstream graph/memory features have something to attach to. You can also trigger ingestion on demand from the **Signals → Trigger Ingestion** modal (`POST /api/v1/signals/ingest`).

### 2. 🧠 The AI Agent Pipeline (LangGraph)
**What:** Turns a raw signal into a fully classified, scored, strategy-decided (and optionally drafted) opportunity through a deterministic, fault-tolerant graph.

**How:** `agents/graph.py` compiles a `StateGraph` once at import. Every node reads/writes a single shared `SalespireState` (a TypedDict). The flow:

```mermaid
flowchart TB
    A([run_agent_pipeline]) --> SIG[signal_node<br/>regex: roles, companies, urgency, content age]
    SIG --> RES[research_node<br/>rule-based enrichment + optional LinkedIn/site]
    RES --> INT[intent_node — Claude, strict JSON<br/>intent class, buying stage, receipts, counter-signals]
    INT --> SCO[scoring_node<br/>5-factor composite — pure math]
    SCO --> STR[strategy_node<br/>thresholds + timing delay]
    STR --> Q{engagement decision?}
    Q -->|dm: score>=70, evaluating/comparing| HR[END → human-review queue]
    Q -->|comment: score>=50| MSG[message_node — Claude draft]
    Q -->|follow >=30 / ignore <20 or noise| E1[END]
    MSG --> E2[END]
```

| Node | Role |
|---|---|
| `signal_node` | Regex/keyword extraction: roles, companies, urgency hints, **content age** (feeds anti-spam). |
| `research_node` | Rule-based enrichment (tools-in-use, industry, company size, budget). Optional Apify LinkedIn/site enrichment when configured. |
| `intent_node` | Claude with a "15-year B2B analyst" prompt → validated JSON: `intent_class`, `buying_stage`, `pain_point`, `urgency`, `confidence`, **receipts**, `suggested_citation`, counter-signals, hijack opportunities. Anti-spam: downgrades stale (>72h) or counter-signalled posts. |
| `scoring_node` | Computes the 5 components + composite (see below) and builds `feature_snapshot`. |
| `strategy_node` | Refines the decision by score thresholds and computes a `timing_delay_hours`. |
| `message_node` | Generates a non-salesy draft and runs the cite-the-post guardrail. |

**Fault tolerance:** every node is wrapped in try/except. A bad LLM response degrades *one* signal (safe defaults: `intent=noise`, scores `0`, `decision=ignore`) — never the whole run.

### 3. 📊 The Scoring Engine
**What:** A single, explainable **0–100 composite score** per signal, from five interpretable components.

**How** (`services/scoring_service.py`): a weighted average of five 0–100 components:

```
Composite = ICP Match × 0.25
          + Authority  × 0.15
          + Intent     × 0.30
          + Urgency    × 0.15
          + Revenue    × 0.15
```

- **ICP Match** — how many ICP facets (industries, personas, sizes, keywords, technologies, pain points) appear in the content.
- **Authority** — author karma, account age, activity, verification.
- **Intent** — `confidence × 100` from the LLM.
- **Urgency** — `(urgency / 5) × 100`.
- **Revenue Potential** — company size + buying stage + intent class + budget signals + tech breadth.

Weights are tunable per org (`scoring_config.weights`) and are auto-normalized to sum to 1.0. Every score is persisted with a `feature_snapshot` (every intermediate value + weights used) so it's fully auditable.

### 4. 🎯 Market Intelligence
**What:** Structured, explainable competitive intelligence attached 1:1 to each signal.

**How** (`services/intelligence_service.py` → `signal_intelligence` table): during scoring it records `buying_stage_v2` (a fine-grained 6-stage journey: `problem_aware → solution_aware → vendor_evaluating → in_poc → post_purchase → regret`), `counter_signal_type` (reasons *not* to engage), `hijack_opportunity` (competitive openings), competitor/ecosystem mentions, a `pre_visit` lead-time flag, and **receipts** (`{feature, contribution, evidence_quote, confidence}`) plus the `suggested_citation` the outreach must quote. Surfaced at `/intelligence/overview`, `/receipts`, `/heatmap`.

### 5. ✉️ Engagement & Human-in-the-Loop
**What:** Converts a scored signal into a guarded, human-approved outreach action — with **no auto-send**.

**How** (`services/engagement_service.py`): `create_engagement` runs the strategy agent to pick `action_type` (`comment`/`dm`/`ignore`), then the message agent to draft content + a `guardrail_snapshot`, persisting the engagement as `queued`. It walks a 9-state lifecycle:

```mermaid
stateDiagram-v2
    [*] --> detected
    detected --> queued: draft generated
    detected --> [*]: ignore
    queued --> approved: rep approves
    queued --> rejected: rep rejects
    approved --> sent: POST /send (emails rep the final draft)
    sent --> awaiting_reply
    awaiting_reply --> escalated
    awaiting_reply --> done
    escalated --> done
```

Three guardrail systems gate outreach **before a human ever sees it**:
1. **Frequency** — max 1 DM/prospect/week, max 3 engagements/account/day. Breaching downgrades `dm → comment → ignore`.
2. **Reputation** — per-community account health (`reputation_capital`): cooldowns, bans, and low health scores block or restrict outreach so accounts don't get burned.
3. **Cite-the-post** — the anti-"AI slop" check: the draft must quote a meaningful phrase from the source post *and* pass a quality rubric, or it's flagged.

**Delivery is human-mediated by design:** Foresignal does **not** post to Reddit/HN/GitHub for you. On `send`, it emails the *approving rep* the final draft + source link (via SendGrid when keyed, otherwise SMTP → Mailpit) so they post it themselves.

### 6. 💰 Revenue Attribution
**What:** Links booked meetings and CRM deals back to the originating signal.

**How** (`api/v1/calendly.py`): the `POST /api/v1/calendly/webhook` endpoint receives Calendly v2 events with (1) **HMAC signature verification**, (2) **idempotency** via a `webhook_deliveries` log (`UNIQUE(provider, delivery_id)` so replays are no-ops), and (3) **multi-strategy attribution** — embedded `foresignal_signal_id`/`foresignal_engagement_id` tracking params → UTM fields → Q&A scan → invitee-email match. `invitee.created` upserts a `RevenueOutcome`; CRM sync (`HubSpot`/`Salesforce`) then records opportunity value and closed status.

### 7. 🕸️ Network & Memory
**What:** Warm-introduction pathfinding (Neo4j) and long-term per-prospect memory (Mem0).

**How:** ingestion mirrors each prospect into a **Neo4j** graph and links community co-activity; `network_service` serves warm paths (cached in the `warm_paths` table). **Mem0** stores typed long-term notes per prospect (preferences, objections, interests, timing) when keyed, with a local fallback otherwise.

### 8. 📘 Playbooks
**What:** Codify repeatable "when X happens, do Y" outreach automations.

**How** (`services/playbook_service.py`): a `Playbook` has a `trigger_type` (`intent_threshold`, `competitor_hijack`, `counter_signal`, `buying_stage`, `keyword_match`, `composite`), a `trigger_config`, and an ordered `action_sequence` (e.g. comment → wait → dm). Guardrails: `max_runs_per_day` and `require_human_approval` (default **true**). Full CRUD + a `simulate` endpoint, with per-run observability (`PlaybookRun.execution_log`).

### 9. 🔐 Authentication & Security
**What:** Multi-tenant auth with short-lived access tokens and refresh rotation.

**How** (`core/security.py`, `services/auth_service.py`): JWT (HS256), 15-min access tokens + 7-day refresh tokens carrying a `jti`. Used refresh `jti`s are denylisted in Redis (replay → 401). Passwords are bcrypt-hashed. Optional Google OAuth. RBAC roles: `owner | admin | manager | sdr | viewer`. Hardening: slowapi rate limiting, per-environment CORS, parameterized queries, secrets only via env, and Swagger gated by `ENABLE_API_DOCS`.

### 10. ⏰ Background Jobs (Celery)
**What:** The autonomous loop and offloaded long work.

**How** (`tasks/celery_app.py`): Redis is broker + result backend. The beat schedule:

| Task | Schedule | Effect |
|---|---|---|
| `schedule_ingestion_for_all_orgs` | every 15 min | Fetch + ingest signals per org |
| `schedule_scoring_for_all_orgs` | every 20 min | Run the agent graph on new signals |
| `schedule_pending_reply_checks` | hourly | Advance sent engagements |
| `schedule_outcome_processing` | daily 02:00 | **Learning agent** re-weights scoring from closed deals |
| `reset_monthly_signal_counts` | monthly | Reset usage counters |

**The learning loop** (`agents/learning_agent.py`): on a closed-won outcome it nudges scoring weights toward the features that scored high in that signal's `feature_snapshot` (and down on closed-lost), renormalizes to 1.0, and keeps an audit log.

### 11. 🖥️ Frontend (Operator Console)
**What:** A React SPA where reps configure their ICP, review scored signals with receipts, approve outreach, and read analytics.

**How** (`frontend/src/`): React 18 + TypeScript + Vite. Auth in a Zustand store (persisted to localStorage); all server state via TanStack Query. The Axios client attaches the bearer token and transparently refreshes on 401. 11 authenticated surfaces — Dashboard, Signals, Engagement, Intelligence, Playbooks, Network, Analytics, Integrations, Team, Billing, Settings — plus login/signup, in the "Ember" coral/amber design system.

---

## Architecture

```mermaid
flowchart TB
    subgraph CLIENT["React SPA :3000"]
        Pages["Dashboard · Signals · Engagement · Intelligence ·<br/>Playbooks · Network · Analytics · Integrations · Team · Billing · Settings"]
    end
    subgraph API["FastAPI :8000 (/api/v1)"]
        R["13 routers (thin controllers)"]
    end
    subgraph SVC["Domain Services (business logic)"]
        S["signal · scoring · intelligence · engagement ·<br/>playbook · network · analytics · crm · billing · auth"]
    end
    subgraph AGENTS["AI Agents — LangGraph + Claude"]
        G["agent_graph: signal → research → intent → scoring → strategy → message"]
        L["learning_agent (outcome feedback loop)"]
    end
    subgraph ASYNC["Async — Celery + Redis"]
        W[Worker]
        B[Beat — 5 scheduled tasks]
    end
    subgraph DATA["Data"]
        PG[("PostgreSQL 16 + pgvector")]
        NEO[("Neo4j 5 — warm-path graph")]
    end

    CLIENT -->|HTTPS + JWT| API --> SVC
    SVC --> AGENTS
    SVC -->|enqueue| W
    B --> W
    W --> AGENTS
    SVC --> PG
    SVC --> NEO
```

**Backend layering rule:** `api/v1/` controllers are thin (validate → call a service → shape response). `services/` hold all business logic and own DB access via `models/`. `agents/` is the LangGraph pipeline; `tasks/` is Celery; `integrations/` wraps every external API; `core/` holds config, DB session, the LLM adapter, and security.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18 + TypeScript, Vite, Tailwind CSS, Zustand, TanStack Query, React Router 7, Recharts, React Hook Form + Zod |
| **Backend** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2 (async/asyncpg), Pydantic Settings, slowapi, python-jose (JWT), passlib (bcrypt) |
| **AI / agents** | LangGraph orchestration, Anthropic Claude (primary), Azure OpenAI (fallback), LangSmith (tracing), Braintrust (eval) |
| **Data** | PostgreSQL 16 + pgvector, Alembic, Neo4j 5, Redis 7 |
| **Async** | Celery worker + Celery beat |
| **Dev infra** | Docker Compose (8 services), Mailpit (local SMTP sink) |

---

## Quick Start (Docker)

**Prerequisites:** Docker + Docker Compose.

```bash
# 1. Clone
git clone https://github.com/haris-ismail/foresignal.git
cd foresignal

# 2. Create your env file from the template
cp .env.example .env
#    → set SECRET_KEY (any random string) and, for live AI, ANTHROPIC_API_KEY

# 3. Bring up the full stack (backend auto-runs migrations + demo seed)
docker compose up --build -d
docker compose ps
```

| Surface | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| Mailpit inbox (sent drafts land here) | http://localhost:8025 |
| Neo4j browser | http://localhost:7474 |

**Demo login:** `demo@foresignal.io` / `demo1234`

> Host ports for Postgres (`55432`) and Redis (`6380`) are remapped to avoid local clashes (override via `POSTGRES_HOST_PORT` / `REDIS_HOST_PORT`). To wipe the DB volume during dev: `docker compose down -v`.

> **Works without any API keys** — email goes to Mailpit and ungated features run with safe fallbacks. Add `ANTHROPIC_API_KEY` to enable live intent classification and message drafting.

---

## Local Development (without Docker)

```bash
# Infra only
docker compose up -d postgres redis neo4j mailpit

# Backend
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r backend/requirements.txt
cd backend && alembic upgrade head && python scripts/seed_demo_data.py
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

# Worker + scheduler (separate shells)
celery -A app.tasks.celery_app worker --loglevel=info
celery -A app.tasks.celery_app beat --loglevel=info

# Frontend
cd ../frontend && npm install && npm run dev -- --port 3000
```

---

## Configuration

All config lives in `backend/app/core/config.py` (Pydantic `Settings`, read from a root `.env`). **Missing optional keys degrade gracefully — they never crash the app.**

**Minimum to boot (Docker):**

```env
POSTGRES_USER=foresignal
POSTGRES_PASSWORD=foresignal_dev
POSTGRES_DB=foresignal
DATABASE_URL=postgresql+asyncpg://foresignal:foresignal_dev@postgres:5432/foresignal
REDIS_URL=redis://redis:6379/0
SECRET_KEY=change-this-to-a-random-64-char-string
SEED_DEMO_DATA=true
```

**Capability unlocks** (add keys to activate the matching feature):

| Capability | Variables |
|---|---|
| LLM | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, `AZURE_OPENAI_*`, `AI_PROVIDER` |
| Ingestion | `GITHUB_TOKEN` (optional), `REDDIT_CLIENT_ID/SECRET`, `APIFY_API_TOKEN` |
| Email | `EMAIL_PROVIDER`, `SMTP_*`, `SENDGRID_API_KEY`, `SENDGRID_FROM_EMAIL` |
| OAuth | `GOOGLE_CLIENT_ID/SECRET`, `GOOGLE_REDIRECT_URI` |
| Graph / memory | `NEO4J_URI/USERNAME/PASSWORD`, `MEM0_API_KEY` |
| Revenue | `CALENDLY_*`, `HUBSPOT_API_KEY`, `SALESFORCE_*` |
| Observability | `LANGCHAIN_API_KEY`, `BRAINTRUST_API_KEY` |

> **Never commit your `.env`** — it's gitignored. Only `.env.example` (placeholders) is tracked. Set `ANTHROPIC_MODEL` explicitly (e.g. `claude-sonnet-4-6`).

---

## The Operator Journey

1. **Settings** → define your ICP: keywords, `hn_keywords`, `hn_feeds`, `github_repos`, `subreddits`. *(Without these, scheduled ingestion has nothing to match.)*
2. **Signals → Trigger Ingestion** → pick sources + terms and run it now (or wait for the 15-min auto-run).
3. **Signals** → review the scored feed; open a signal to see the composite-score breakdown and **receipts** (exact quotes).
4. **Engagement** → the approval queue (highest score first). Read the AI draft + guardrail verdict, edit if needed, **Approve / Reject**, then **Send** (which emails you the final draft + source link to post).
5. **Intelligence / Network / Analytics** → competitive receipts, warm paths, and the signal → meeting → revenue funnel.
6. **Revenue** flows back automatically when Calendly fires `invitee.created` and CRM sync runs.

---

## API Overview

Everything is under `/api/v1/`; `GET /health` is at the root. Swagger (`/docs`) is the always-current contract.

| Domain | Key endpoints |
|---|---|
| `auth` | `POST /register` · `POST /login` · `GET /me` · `POST /refresh` · `GET /google` |
| `org` | `GET /` · `PATCH /` · `GET /members` · `POST /invite` · `PATCH /members/{id}/role` |
| `signals` | `GET /` · `GET /stats` · `GET /{id}` · `POST /ingest` · `PATCH /{id}/ignore` |
| `scoring` | `POST /signals/{id}/score` · `GET /signals/{id}/score` · `PATCH /org/scoring-config` |
| `engagement` | `GET /queue` · `POST /` · `PATCH /{id}/approve\|reject\|reply` · `POST /{id}/send` |
| `intelligence` | `GET /overview` · `GET /receipts` · `GET /heatmap` |
| `playbooks` | `GET /` · `POST /` · `PATCH /{id}` · `DELETE /{id}` · `GET /runs` · `POST /{id}/simulate` |
| `network` | `GET /overview` · `GET\|POST /prospects/{id}/memory` |
| `analytics` | `GET /dashboard` · `GET /funnel` · `GET /platforms` · `GET /model-performance` |
| `crm` | `POST /{hubspot\|salesforce}/connect` · `GET /status` · `POST /sync` |
| `calendly` | `POST /webhook` (HMAC-verified) |
| `integrations` | `GET /status` · `GET /auth-providers` |

---

## Data Model

PostgreSQL 16 + pgvector — **14 tables** across 4 Alembic migrations.

```mermaid
erDiagram
    organizations ||--o{ users : has
    organizations ||--o{ signals : owns
    organizations ||--o{ prospects : owns
    organizations ||--o{ playbooks : defines
    signals ||--|| signal_scores : scored
    signals ||--|| signal_intelligence : enriched
    signals ||--o{ engagements : drives
    signals ||--o{ revenue_outcomes : "attributed to"
    engagements ||--o{ revenue_outcomes : produces
    users ||--o{ engagements : approves
    prospects ||--o{ prospect_memory : remembers
    prospects ||--o{ warm_paths : "reachable via"
    playbooks ||--o{ playbook_runs : executes
```

`signal_scores` and `signal_intelligence` are strict **1:1** with `signals` (and upserted, not inserted, so re-scoring never duplicates). `webhook_deliveries` is a standalone idempotency log. `feature_snapshot`/`explainability` make every score auditable.

---

## Integrations

Every integration is gated by `is_configured()` and surfaced live at `GET /api/v1/integrations/status`. Legend: 🟢 **Live** · 🟡 **Credential-gated** · ⚪ **Planned**.

| Integration | Purpose | Status |
|---|---|---|
| **HackerNews** | Primary signal ingestion (Firebase REST) | 🟢 Live |
| **GitHub Issues** | Signal ingestion from repo issues | 🟢 Live |
| **Anthropic Claude** | Intent classification + message drafting | 🟢 Live (key required) |
| **SMTP / Mailpit** | Default email delivery | 🟢 Live |
| **Neo4j** | Warm-path prospect graph | 🟢 Live (Docker) |
| **Reddit** | Public ingestion / PRAW posting | 🟡 Opportunistic / gated |
| **SendGrid** | Email delivery (preferred when keyed) | 🟡 Gated (SMTP fallback) |
| **Google OAuth** | Social sign-in | 🟡 Gated |
| **HubSpot / Salesforce** | CRM sync + revenue attribution | 🟡 Gated |
| **Calendly** | Meeting booking + webhook attribution | 🟡 Gated (receiver live) |
| **Apify** | Web / LinkedIn / company enrichment | 🟡 Gated |
| **LangSmith / Braintrust** | LLM tracing / message eval | 🟡 Gated (local rubric fallback) |
| **Mem0** | Long-term prospect memory | 🟡 Gated (local fallback) |
| **Azure OpenAI** | LLM fallback when Anthropic absent | ⚪ Fallback path |
| **Cohere / Temporal** | Embeddings / durable workflows | ⚪ Planned |

---

## Project Structure

```text
backend/app/
├── main.py                # FastAPI app factory, middleware, /health
├── core/                  # config, database, llm adapter, security, middleware
├── api/v1/                # 13 thin routers
├── services/              # business logic (signal, scoring, engagement, ...)
├── agents/                # LangGraph graph + signal/research/intent/strategy/message/learning agents
├── models/                # SQLAlchemy models → 14 tables
├── tasks/                 # Celery app + ingestion/scoring/engagement tasks
├── integrations/          # one client per external service
└── alembic/versions/      # migrations 001–004

frontend/src/
├── main.tsx / App.tsx     # root, routing, guards, error boundary
├── api/                   # Axios client + per-domain modules
├── stores/                # Zustand (auth, ui)
├── hooks/                 # TanStack Query hooks
├── pages/                 # 11 app surfaces + login/signup
└── components/            # layout, signals, engagement, analytics, ui, auth

docs/                      # deep-dive guides (see below)
docker-compose.yml         # 8-service local stack
```

---

## Further Reading

In-depth docs live in [`docs/`](docs/):

- [docs/project-guide.md](docs/project-guide.md) — the full end-to-end developer guide (module deep-dives, diagrams, data model)
- [docs/product-architecture.md](docs/product-architecture.md) — product, competitor, and ops view
- [TESTING_MANUAL.md](TESTING_MANUAL.md) · [INGESTION_TEST_GUIDE.md](INGESTION_TEST_GUIDE.md)

---

<sub>Built with FastAPI, LangGraph, Claude, React, PostgreSQL, and Neo4j. Foresignal recognizes intent where buyers already are — in the open.</sub>
