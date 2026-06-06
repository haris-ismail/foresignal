# Foresignal — Complete Project Guide

> **A developer's end-to-end guide to what Foresignal is, how every module works, and how to run it.**
>
> This document is grounded in the current source tree (verified against code, not just prose). Diagrams are written in **Mermaid** — they render automatically on GitHub and in VS Code (install the *Markdown Preview Mermaid Support* extension, then open the Markdown preview).
>
> Companion docs: [README.md](../README.md) (setup), [product-architecture.md](product-architecture.md) (product/competitor/ops), [workflow-diagram.md](workflow-diagram.md) (legacy diagrams), [change-report.md](change-report.md) (what changed vs. the pulled baseline), [TESTING_MANUAL.md](../TESTING_MANUAL.md), [INGESTION_TEST_GUIDE.md](../INGESTION_TEST_GUIDE.md).

---

## Table of Contents

1. [What Foresignal Is](#1-what-foresignal-is)
2. [Core Concepts & Glossary](#2-core-concepts--glossary)
3. [How It Works — End to End](#3-how-it-works--end-to-end)
4. [System Architecture](#4-system-architecture)
5. [Module Deep-Dives](#5-module-deep-dives)
   - [5.1 Ingestion](#51-ingestion)
   - [5.2 The AI Agent Pipeline (LangGraph)](#52-the-ai-agent-pipeline-langgraph)
   - [5.3 The Scoring Engine](#53-the-scoring-engine)
   - [5.4 Market Intelligence](#54-market-intelligence)
   - [5.5 Engagement & Human-in-the-Loop](#55-engagement--human-in-the-loop)
   - [5.6 Revenue Attribution](#56-revenue-attribution)
   - [5.7 Network & Memory](#57-network--memory)
   - [5.8 Playbooks](#58-playbooks)
   - [5.9 Authentication & Security](#59-authentication--security)
   - [5.10 Background Jobs (Celery)](#510-background-jobs-celery)
   - [5.11 Frontend](#511-frontend)
6. [Data Model](#6-data-model)
7. [External Integrations Matrix](#7-external-integrations-matrix)
8. [How to Use It](#8-how-to-use-it)
9. [Configuration & Environment](#9-configuration--environment)
10. [Appendix: Key File Map](#10-appendix-key-file-map)

---

## 1. What Foresignal Is

**Foresignal is an AI Community-Intent Revenue Engine.** It finds high-intent B2B buyers inside *public community conversations* — HackerNews, GitHub issues, Reddit — **before** those people ever fill in a contact form or visit your website, then it turns each conversation into a scored, explainable, human-approved outreach opportunity and attributes any resulting revenue back to the originating post.

The product thesis is **community-intent-first**, in contrast to the website-visitor-first model of most intent tools (which can only react once a prospect lands on your site). Foresignal's wedge is acting on intent that surfaces *upstream* of the website.

Three principles run through the whole codebase and should be preserved in any change:

| Principle | What it means in code |
|---|---|
| **Explainability** | Every score carries a `feature_snapshot` and `explainability` receipts — exact quotes from the source post that justify the classification. Nothing is a black box. |
| **Human-in-the-loop** | The AI drafts; a human approves. No outbound message is auto-sent — the engagement state machine forces an `approved` step, and high-intent DMs route to a human-review queue. |
| **Graceful degradation** | Every external integration is gated by an `is_configured()` check. Missing a key never crashes the backend; the feature shows "Coming Soon" and a safe fallback runs (e.g. SMTP/Mailpit when SendGrid is absent). |

**What it does, in one sentence per stage:** *ingest* community signals → *enrich & classify* buying intent with LLM agents → *score* with an explainable 5-factor model → *recommend & draft* guarded outreach → *route* to a human for approval → *attribute* meetings and revenue back to the source → *learn* from closed outcomes.

---

## 2. Core Concepts & Glossary

| Term | Definition |
|---|---|
| **Signal** | One ingested community item (a post or comment) from a platform. Stored in `signals`. Deduplicated by `dedup_hash = sha256(platform:url)`. |
| **Platform** | The source of a signal: `reddit`, `linkedin`, `hackernews`, `github` (the `PlatformType` enum). |
| **ICP config** | An org's *Ideal Customer Profile* (JSONB on `organizations.icp_config`): target industries, personas, company sizes, keywords, plus source-specific terms (`hn_keywords`, `hn_feeds`, `github_repos`, `subreddits`). Drives both **what gets ingested** and **how it scores**. |
| **Intent class** | LLM classification of buying intent: `evaluating` / `complaining` / `comparing` / `planning` / `general` / `noise`. |
| **Buying stage** | Coarse: `awareness` / `consideration` / `decision` / `none`. Fine-grained v2: `problem_aware` → `solution_aware` → `vendor_evaluating` → `in_poc` → `post_purchase` → `regret`. |
| **Composite score** | The 0–100 headline score = weighted sum of 5 components (ICP match, authority, intent, urgency, revenue potential). |
| **feature_snapshot** | Immutable JSONB capture of every intermediate value + weights used for a score — the audit trail. |
| **Receipts / explainability** | The exact `evidence_quote`s extracted from the post that justify the classification, plus a `suggested_citation` the outreach message must quote. |
| **Counter-signal** | A reason *not* to engage (`already_purchased_competitor`, `rejected_us`, `churned_from_us`, `burned_by_outreach`, `out_of_icp`, …). Downgrades or suppresses outreach. |
| **Hijack opportunity** | A competitive opening (`competitor_complaint`, `feature_gap`, `stack_replacement`, `competitor_alternatives_ask`). |
| **Engagement** | A unit of outreach derived from a signal. Has an `action_type` (`comment` / `dm` / `ignore`) and walks a 9-state lifecycle. |
| **Cite-the-post guardrail** | The anti-"AI slop" check: a generated message must quote a meaningful phrase from the source post *and* pass a quality rubric, or it's flagged. |
| **Reputation capital** | Per-community account health that throttles outreach (cooldowns, bans, min health) so outreach accounts don't get burned. |
| **Warm path** | A cached Neo4j path connecting a target prospect to your network for warm introductions. |
| **Playbook** | A trigger→action automation recipe (e.g. *competitor hijack* → comment, wait, dm). |
| **Revenue outcome** | The attribution record linking a `signal` (+ `engagement`) to a CRM meeting/opportunity/closed deal. |

---

## 3. How It Works — End to End

The complete lifecycle, from a stranger's HackerNews comment to attributed revenue and a learning update:

```mermaid
sequenceDiagram
    autonumber
    participant SRC as Source (HN / GitHub / Reddit)
    participant Beat as Celery Beat
    participant Worker as Celery Worker
    participant Ingest as signal_service
    participant DB as PostgreSQL
    participant Graph as LangGraph agent_graph
    participant LLM as Claude
    participant UI as React UI
    participant Rep as Sales Rep
    participant Email as email_provider
    participant Cal as Calendly
    participant CRM as HubSpot / Salesforce

    Beat->>Worker: every 15m — schedule_ingestion_for_all_orgs
    Worker->>SRC: fetch posts/issues/threads (keyword filtered)
    SRC-->>Worker: raw signal dicts
    Worker->>Ingest: ingest_signal() per item
    Ingest->>DB: dedup check, INSERT signal (status=new), upsert Prospect
    Beat->>Worker: every 20m — schedule_scoring_for_all_orgs
    Worker->>Graph: run_agent_pipeline(signal)
    Graph->>LLM: intent classification (strict JSON)
    LLM-->>Graph: intent + receipts + suggested_citation
    Graph->>DB: SignalScore + SignalIntelligence (status=scored)
    Rep->>UI: review scored feed + receipts
    UI->>DB: POST /engagement — strategy + draft generated (queued)
    Rep->>UI: approve / edit draft
    UI->>Email: POST /engagement/{id}/send
    Email-->>Rep: emails final draft + source link to post manually
    Cal->>UI: webhook invitee.created (HMAC-verified)
    UI->>DB: create/update RevenueOutcome (meeting_scheduled)
    CRM->>DB: opportunity + closed-won (sync)
    Note over Beat,DB: daily 02:00 UTC — learning_agent re-weights scoring from closed outcomes
```

Each numbered hop maps to a module in §5. The two **Celery Beat** ticks (ingest @15m, score @20m) are what make the system run autonomously; everything after "review scored feed" is human-driven through the UI/API.

---

## 4. System Architecture

### 4.1 Tech stack

| Layer | Technology |
|---|---|
| **Frontend** | React 18 + TypeScript, Vite, Tailwind CSS ("Ember" design system), Zustand (auth), TanStack Query (server state), React Router 7, Recharts, React Hook Form + Zod, Sonner |
| **Backend** | Python 3.12, FastAPI, Uvicorn, SQLAlchemy 2 (async / asyncpg), Pydantic Settings, slowapi (rate limit), python-jose (JWT), passlib (bcrypt), httpx |
| **AI / agents** | LangGraph orchestration, Anthropic Claude (primary LLM), Azure OpenAI (fallback), LangSmith (tracing), Braintrust (eval) |
| **Data** | PostgreSQL 16 + pgvector, Alembic migrations, Neo4j 5 (graph), Redis 7 (Celery broker/backend) |
| **Async** | Celery worker + Celery beat |
| **Dev infra** | Docker Compose (8 services), Mailpit (local SMTP sink) |

### 4.2 Layered architecture

```mermaid
flowchart TB
    subgraph CLIENT["Client — React SPA :3000"]
        Pages["11 app pages + login/signup: Dashboard, Signals, Engagement,<br/>Intelligence, Playbooks, Network, Analytics, Integrations, Team, Billing, Settings"]
        Stores["Zustand authStore · TanStack Query cache"]
    end
    subgraph API["API — FastAPI :8000  (/api/v1)"]
        Controllers["13 routers: auth · org · signals · scoring · engagement ·<br/>analytics · crm · billing · calendly · integrations · intelligence · playbooks · network"]
    end
    subgraph SVC["Domain Services (business logic)"]
        S1["signal · scoring · intelligence"]
        S2["engagement · playbook · network"]
        S3["analytics · crm · billing · auth"]
    end
    subgraph AGENTS["AI Agents — LangGraph + Claude"]
        G["agent_graph: signal → research → intent → scoring → strategy → message"]
        L["learning_agent (outcome feedback loop)"]
    end
    subgraph ASYNC["Async — Celery + Redis"]
        W["Worker"]
        B["Beat — 5 scheduled tasks"]
        R[("Redis 7")]
    end
    subgraph DATA["Data"]
        PG[("PostgreSQL 16 + pgvector")]
        NEO[("Neo4j 5 — warm-path graph")]
    end
    subgraph EXT["External (credential-gated)"]
        E1["Claude / Azure OpenAI"]
        E2["HN · GitHub · Reddit · Apify"]
        E3["SendGrid/SMTP · Calendly · HubSpot/Salesforce"]
        E4["Mem0 · Temporal · Cohere · LangSmith · Braintrust"]
    end

    CLIENT -->|"HTTPS + JWT"| API
    API --> SVC
    SVC --> AGENTS
    SVC -->|"enqueue"| R --> W
    B --> R
    W --> AGENTS
    SVC --> PG
    SVC --> NEO
    AGENTS --> E1
    W --> E2
    SVC --> E3
    AGENTS --> E4
```

**Backend layering rule (in `backend/app/`):** `api/v1/` controllers are thin — they validate input (Pydantic `schemas/`), call a `services/` function, and shape the response. `services/` hold all business logic and own DB access via `models/` (SQLAlchemy). `agents/` is the LangGraph pipeline; `tasks/` is Celery; `integrations/` wraps every external API; `core/` holds config, DB session, the LLM adapter, security, and middleware.

### 4.3 Deployment — the 8-service Docker stack

```mermaid
flowchart LR
    subgraph host["docker-compose.yml — 8 services"]
        FE["frontend<br/>Vite :3000"]
        BE["backend<br/>FastAPI :8000<br/>(runs alembic migrations)"]
        CW["celery_worker"]
        CB["celery_beat"]
        PG[("postgres<br/>pgvector — host :55432")]
        RD[("redis — host :6380")]
        MP["mailpit<br/>SMTP :1025 · inbox :8025"]
        NEO[("neo4j<br/>HTTP :7474 · Bolt :7687")]
    end
    FE -->|"proxy /api"| BE
    BE --> PG
    BE --> RD
    BE --> NEO
    BE --> MP
    CW --> PG
    CW --> RD
    CW --> NEO
    CB --> RD
    CW -. "depends_on: backend healthy" .-> BE
    CB -. "depends_on: backend healthy" .-> BE
```

**Migration ordering (important):** only the **backend** service runs `alembic upgrade head` (in `docker-entrypoint.sh`). The `celery_worker` and `celery_beat` services have `entrypoint: []` and `depends_on: backend (service_healthy)`, so they start *after* migrations have applied — this fixes a race where all three raced on the `alembic_version` row. The backend container's startup is: wait for Postgres → `alembic upgrade head` → optional demo seed (`SEED_DEMO_DATA=true`) → `uvicorn app.main:app`.

---

## 5. Module Deep-Dives

Each module below follows the same shape: **Purpose → Mechanism → Key files → Status.**

### 5.1 Ingestion

**Purpose.** Pull buying-intent conversations from public communities and persist them as deduplicated `signals`. Since the original Apify Reddit actor died and Reddit now 403-blocks unauthenticated server reads, the live ingestion sources are **HackerNews** and **GitHub** (both free, keyless), with a **Reddit** public path ready for when it works.

**Mechanism.**

```mermaid
flowchart TB
    Beat["Celery Beat — every 15m"] --> Sched["schedule_ingestion_for_all_orgs"]
    Sched -->|"per org that has ICP sources"| Run["run_signal_ingestion(org_id)"]
    Run --> HN["HackerNewsClient<br/>Firebase REST"]
    Run --> GH["GitHubIssuesClient<br/>REST, optional token"]
    Run --> RD["PublicRedditClient<br/>JSON → PullPush fallback"]
    HN --> Norm["raw signal dicts"]
    GH --> Norm
    RD --> Norm
    Norm --> Ingest["ingest_signal()"]
    Ingest --> Dedup{"dedup_hash exists?"}
    Dedup -->|yes| Skip["skip — return existing"]
    Dedup -->|no| Insert["INSERT signal (status=new)<br/>+ bump signal_count_month<br/>+ upsert Prospect (deterministic UUID5)"]
    Insert --> Neo["sync_signal_to_neo4j (best-effort, async)"]
    Insert --> Score["picked up by scoring run (every 20m)"]
```

- **Multi-source dispatch** (`tasks/ingestion_tasks.run_signal_ingestion`): `sources` defaults to `["hackernews", "github", "reddit"]`, each guarded by whether the org's `icp_config` supplies the inputs that source needs. A subtle but important rule: an explicit `keywords` argument from the **manual ingest form** must win for HN too, otherwise a stored `hn_keywords` would silently shadow what the user just typed.
- **HackerNews** (`integrations/hackernews.py`): hits the public Firebase API (`topstories`/`newstories`/`askstories` → `item/{id}`), keyword-filters titles+selftext, then expands the top *N* comments per matched story. No auth, no rate limit.
- **GitHub** (`integrations/github.py`): pulls recent issues from configured `owner/name` repos (filtering out PRs), keyword-filters title+body, expands top comments. Anonymous is 60 req/hr; an optional `GITHUB_TOKEN` raises it to 5000 req/hr.
- **Reddit** (`integrations/reddit.py` → `PublicRedditClient`): tries Reddit's unauthenticated JSON, falls back to the free **PullPush** API when Reddit blocks the host. (The credentialed AsyncPRAW client is used only for *posting* replies, never ingestion.)
- **Persistence & dedup** (`services/signal_service.ingest_signal`): computes `dedup_hash = sha256("{platform}:{url}")`; if present, returns the existing row. Otherwise inserts the `Signal` (status `new`), bumps `organizations.signal_count_month` (for billing/usage), and **upserts a `Prospect`** keyed by a deterministic `uuid5(org:platform:handle)` so downstream graph/memory features have something to attach to.
- **Graph fan-out** (`sync_signal_to_neo4j`): after each ingest the task mirrors the prospect into Neo4j (best-effort — a graph outage never blocks ingestion).

**Manual trigger.** The UI's "Trigger Ingestion" modal calls `POST /api/v1/signals/ingest` (`ManualIngestRequest`: source toggles, subreddits, keywords, HN feeds, GitHub repos), which enqueues `run_signal_ingestion` with overrides.

**Key files.** `tasks/ingestion_tasks.py`, `integrations/{hackernews,github,reddit,apify_client}.py`, `services/signal_service.py`, `api/v1/signals.py`.

**Status.** 🟢 **Live** — HackerNews + GitHub. 🟡 Reddit public path works opportunistically; credentialed posting is gated.

### 5.2 The AI Agent Pipeline (LangGraph)

**Purpose.** Turn a raw signal into a fully classified, scored, strategy-decided (and optionally drafted) opportunity through a deterministic, fault-tolerant graph.

**Mechanism.** `agents/graph.py` builds and compiles a `StateGraph` once at import time into the module-level `agent_graph`. Every node reads and writes a single shared `ForesignalState` (a `TypedDict` in `agents/state.py`). `run_agent_pipeline(...)` seeds the initial state and calls `agent_graph.ainvoke(...)`.

```mermaid
flowchart TB
    Start([run_agent_pipeline]) --> SIG["signal_node — regex extraction<br/>roles · companies · urgency hint · content age"]
    SIG --> RES["research_node — rule-based enrichment<br/>tools · industry · company size · budget<br/>(+ optional Apify LinkedIn/site enrichment)"]
    RES --> INT["intent_node — Claude, strict JSON<br/>intent_class · buying_stage · receipts · counter-signal<br/>anti-spam overrides"]
    INT --> SCO["scoring_node — pure math<br/>ICP · Authority · Intent · Urgency · Revenue → composite"]
    SCO --> STR["strategy_node — thresholds + timing delay"]
    STR --> Q{"engagement_decision?"}
    Q -->|"dm  (score≥70, evaluating/comparing)"| HR["END → human-review queue"]
    Q -->|"comment  (score≥50)"| MSG["message_node — Claude draft"]
    Q -->|"follow (≥30) · ignore (<20 or noise)"| END1["END"]
    MSG --> END2["END"]
```

Node-by-node:

| Node | File | Sync/async | What it does |
|---|---|---|---|
| `signal_node` | `signal_agent.py` | sync | Regex/keyword extraction: roles, companies, urgency hint, content-length bucket, question count, comparison-language flag, **content age in hours** (feeds anti-spam). |
| `research_node` | `research_agent.py` | async | Rule-based enrichment: tools-in-use (10 tech categories), industry, company size, budget signals, team size, competitive landscape. If Apify is configured *and* role/company is missing, optionally enriches a LinkedIn profile + company site (in-memory rate-limit of 50 calls/hr). |
| `intent_node` | `intent_agent.py` | async (LLM) | Calls Claude with a strict "15-year B2B analyst" system prompt; returns validated JSON: `intent_class`, `buying_stage(_v2)`, `pain_point`, `urgency` 1–5, `confidence` 0–1, `receipts`, `suggested_citation`, `counter_signal_type`, `hijack_opportunity`, `recommended_angle`. **Anti-spam overrides:** a `dm` is downgraded to `comment` if the post is >72h old, and to `follow` if a counter-signal is present. |
| `scoring_node` | `graph.py` | async (no I/O) | Computes the 5 components and the composite (see §5.3) and builds `feature_snapshot`. |
| `strategy_node` | `graph.py` | async | Refines `engagement_decision` by composite-score thresholds and computes a `timing_delay_hours`; downgrades `dm`→`comment` when `confidence < 0.3`. |
| `message_node` | `graph.py` → `message_agent.py` | async (LLM) | Only reached on the `comment` path (the conditional edge sends `dm`→human review, `ignore`→skip). Generates a non-salesy draft and runs the cite-the-post guardrail. |

**Fault tolerance.** Every node is wrapped in try/except; on failure it appends to `state["errors"]` and returns safe defaults (`intent="noise"`, scores `0`, `decision="ignore"`). **The pipeline always completes** — a bad LLM response degrades one signal, never the run.

**Two strategy/message code paths (don't confuse them).** The graph's `strategy_node`/`message_node` run during *scoring*. A second, standalone pair — `agents/strategy_agent.evaluate_strategy()` and `agents/message_agent.generate_outreach_message()` — is called by `engagement_service` when a human/playbook actually *creates* an engagement (see §5.5). The standalone strategy path additionally enforces frequency + reputation guardrails against the DB.

**Key files.** `agents/graph.py`, `agents/state.py`, `agents/{signal,research,intent,strategy,message,learning}_agent.py`, `core/llm.py`.

**Status.** 🟢 **Live** (requires an LLM key; see §7).

### 5.3 The Scoring Engine

**Purpose.** Produce a single, explainable 0–100 `composite_score` per signal from five interpretable components.

**Mechanism** (`services/scoring_service.py`). Five components, each normalized to 0–100, combined as a weighted average:

```mermaid
flowchart LR
    subgraph IN["Component scores (each 0-100)"]
        A["ICP Match<br/>keyword/persona/industry/size match vs icp_config"]
        B["Authority<br/>karma · account age · activity · verified"]
        C["Intent<br/>= confidence × 100"]
        D["Urgency<br/>= (urgency / 5) × 100"]
        E["Revenue Potential<br/>company size + buying stage + intent + budget + tech breadth"]
    end
    A -->|"× 0.25"| SUM(("Composite<br/>0-100"))
    B -->|"× 0.15"| SUM
    C -->|"× 0.30"| SUM
    D -->|"× 0.15"| SUM
    E -->|"× 0.15"| SUM
    SUM --> SNAP["feature_snapshot + explainability receipts (JSONB)"]
```

- **Default weights** (`DEFAULT_WEIGHTS`): ICP 0.25, Authority 0.15, Intent 0.30, Urgency 0.15, Revenue 0.15. An org can override via `scoring_config.weights`; `calculate_composite_score` normalizes whatever weights it's given to sum to 1.0.
- **ICP match** counts how many ICP facets (industries, company_stages, geographies, personas, company_sizes, keywords, technologies, pain_points) appear in the content, normalized, with a small absolute-match bonus (cap +20).
- **Authority** buckets `author_karma`, `account_age_days`, post/comment activity, and verification — and returns a neutral 30 when there's no metadata at all.
- **Revenue potential** sums company-size, buying-stage, intent-class, budget-signal, and tech-stack-breadth sub-scores.
- **Persistence** (`score_signal`): upserts a `SignalScore` (1:1 with the signal) carrying all five components, the composite, `feature_snapshot`, raw `llm_extraction`, and an `explainability` block; it also upserts the matching `SignalIntelligence` row (see §5.4). The upsert (rather than insert) is what prevents duplicate score/intelligence rows on re-scoring.

**Tuning endpoint.** `PATCH /api/v1/scoring/org/scoring-config` validates and merges custom weights; `GET/POST /api/v1/scoring/signals/{id}/score` reads/triggers a score.

**Key files.** `services/scoring_service.py`, `scoring_node` in `agents/graph.py`, `tasks/scoring_tasks.py`, `api/v1/scoring.py`.

**Status.** 🟢 **Live.**

### 5.4 Market Intelligence

**Purpose.** The differentiator layer: structured, explainable competitive intelligence attached 1:1 to each signal, kept separate from the core `signals` table so the base schema stays stable.

**Mechanism.** During scoring, `services/intelligence_service.classify_content()` produces a baseline classification which is then enriched with the LLM's extraction and written to `signal_intelligence`:

- `buying_stage_v2` (fine-grained 6-stage journey), `counter_signal_type`, `hijack_opportunity`
- `competitor_mentions`, `ecosystem_mentions`
- `pre_visit` flag + `first_visit_at` (the "detected before they visited" lead-time metric)
- `receipts` (structured `{feature, contribution, evidence_quote, confidence}`) and `suggested_citation` (the exact phrase outreach must quote)

**API.** `GET /api/v1/intelligence/overview` (buying-stage mix, competitor mentions, counter-signals, hijack openings), `GET /api/v1/intelligence/receipts` (signals + exact quotes), `GET /api/v1/intelligence/heatmap` (score heatmap).

**Key files.** `models/signal_intelligence.py`, `services/intelligence_service.py`, `api/v1/intelligence.py`, `schemas/intelligence.py`.

**Status.** 🟢 **Live** (richer with an LLM key).

### 5.5 Engagement & Human-in-the-Loop

**Purpose.** Convert a scored signal into a guarded, human-approved outreach action, tracked through a strict state machine — with **no auto-send**.

**Mechanism** (`services/engagement_service.py`). `create_engagement` loads the signal + its score, runs `strategy_agent.evaluate_strategy()` to pick `action_type`, then (for non-ignore) `message_agent.generate_outreach_message()` to draft content + a `guardrail_snapshot`, and persists the engagement as `queued`.

The 9-state lifecycle (`EngagementState`):

```mermaid
stateDiagram-v2
    [*] --> detected
    detected --> queued: action != ignore (draft generated)
    detected --> [*]: ignore (no outreach)
    queued --> approved: rep approves — PATCH /approve
    queued --> rejected: rep rejects — PATCH /reject
    approved --> sent: POST /send (emails rep + logs)
    sent --> awaiting_reply: reply recorded — PATCH /reply
    awaiting_reply --> escalated: needs follow-up
    awaiting_reply --> done
    escalated --> done
    rejected --> [*]
    done --> [*]
```

*(`scored` is also a defined state; `escalated`/`done` transitions are driven by the hourly reply-check task.)*

Three guardrail systems gate outreach **before** a human ever sees it:

1. **Frequency guardrails** (`strategy_agent.check_frequency_guardrails`): max **1 DM per prospect per week**, max **3 engagements per account per day**. Breaching a limit downgrades `dm`→`comment`→`ignore`.
2. **Reputation guardrails** (`check_reputation_guardrails` vs. `reputation_capital`): a `banned_until`/`cooldown_until` window or low `health_score` (<35 = ignore, <55 = public-comment-only) blocks the outreach. Missing reputation rows are treated as neutral so workflows keep working until the table is seeded.
3. **Cite-the-post guardrail** (`message_agent.validate_cite_the_post_guardrail`): the draft must contain a meaningful phrase overlap with the source post **and** pass the quality rubric (local heuristic `assess_message_quality` 0–100, plus Braintrust if configured). Failing caps the quality score at 49 and records the verdict into `engagement.guardrail_snapshot`.

**Delivery is human-mediated by design** (`send_engagement`): Foresignal does **not** post to Reddit/HN/GitHub on your behalf. On `send` it emails the *approving rep* the final draft + source link (via the provider-agnostic `email_provider` — SendGrid when keyed, otherwise SMTP→Mailpit) so they post it themselves. State moves to `sent` regardless of email success; `delivery_status` records `email_sent` vs `logged`.

**API.** `GET /engagement/queue` (approval queue, ordered by score), `POST /engagement` (create), `PATCH /engagement/{id}/approve|reject|reply`, `POST /engagement/{id}/send`, `GET /engagement/stats`.

**Key files.** `services/engagement_service.py`, `agents/strategy_agent.py`, `agents/message_agent.py`, `integrations/{email_provider,sendgrid}.py`, `models/engagement.py`, `api/v1/engagement.py`.

**Status.** 🟢 **Live** (email defaults to Mailpit; Braintrust eval is an optional add-on to the local rubric).

### 5.6 Revenue Attribution

**Purpose.** Close the loop: link booked meetings and CRM deals back to the originating signal so revenue is attributable to a specific community thread.

**Mechanism** (`api/v1/calendly.py`). `POST /api/v1/calendly/webhook` receives Calendly v2 events:

1. **Signature check** — validates the `Calendly-Webhook-Signature` HMAC via `integrations/calendly_client.webhook_signature_valid`; rejects with 401 if invalid.
2. **Idempotency** — inserts a `webhook_deliveries` row first (`UNIQUE(provider, delivery_id)`); a replay returns `"duplicate"` without reprocessing (providers retry even after a 2xx).
3. **Multi-strategy attribution** (`_extract_attribution`, in priority order): (a) `tracking.foresignal_signal_id` / `foresignal_engagement_id` embedded in the scheduling link, (b) UTM fields (`utm_content`/`utm_term`), (c) scan `questions_and_answers`, (d) fall back to matching the invitee email against the rep who approved an engagement.
4. **Outcome** — `invitee.created` upserts a `RevenueOutcome` (`meeting_scheduled=true`, `meeting_at`); `invitee.canceled` reverses it. Returns **200 even on attribution failure** so Calendly doesn't retry-thrash.

CRM sync (`services/crm_service.py`, `integrations/{hubspot,salesforce}.py`, `api/v1/crm.py`) pushes contacts/opportunities and records `crm_opportunity_id`, `opportunity_value`, `closed_status`, and `revenue_amount` on the outcome. Closed-won outcomes feed the learning loop (§5.10).

**Key files.** `api/v1/calendly.py`, `integrations/calendly_client.py`, `models/{webhook_delivery,revenue_outcome}.py`, `services/{crm_service,analytics_service}.py`.

**Status.** 🟡 **Credential-gated** — the webhook receiver and attribution logic are live; they activate fully with `CALENDLY_WEBHOOK_SIGNING_KEY` and CRM keys.

### 5.7 Network & Memory

**Purpose.** Premium relationship features: warm-introduction pathfinding (Neo4j) and long-term per-prospect memory (Mem0).

**Mechanism.**
- **Neo4j graph** (`integrations/neo4j_client.py`, `services/network_service.py`): ingestion mirrors each prospect into the graph (`upsert_prospect`) and links community co-activity (`link_coactivity`). `network_service` serves live stats and warm paths (`overview_counts`, `list_warm_paths`); cached results land in the `warm_paths` table (path nodes/edges, length, strength). A one-off backfill exists in `scripts/backfill_neo4j_graph.py`.
- **Prospect memory** (`integrations/mem0_client.py`, `models/prospect_memory.py`): typed long-term notes per prospect (`preference`, `objection`, `interest`, `context`, `interaction`, `competitive`, `timing`). Backed by Mem0 when keyed; stored locally otherwise.
- **Reputation capital** (`models/reputation.py`): per-community account health that powers the §5.5 reputation guardrails.

**API.** `GET /api/v1/network/overview`, `GET|POST /api/v1/network/prospects/{id}/memory`.

**Key files.** `integrations/{neo4j_client,mem0_client}.py`, `services/network_service.py`, `models/{warm_path,prospect_memory,reputation}.py`, `api/v1/network.py`.

**Status.** 🟢 Neo4j graph is **Live in the Docker stack** (the `neo4j` service + injected `NEO4J_URI`). 🟡 Mem0 is credential-gated with a local fallback.

### 5.8 Playbooks

**Purpose.** Codify repeatable "when X happens, do Y" outreach automations with built-in guardrails.

**Mechanism** (`models/playbook.py`, `services/playbook_service.py`). A `Playbook` has a `trigger_type` (`intent_threshold`, `competitor_hijack`, `counter_signal`, `buying_stage`, `keyword_match`, `composite`), a `trigger_config`, and an ordered `action_sequence` (JSONB, e.g. comment → wait → dm). Guardrails: `max_runs_per_day` and `require_human_approval` (default **true**). Stats (`total_runs`, `meetings_booked`, `revenue_influenced`) and per-run observability (`PlaybookRun` with `execution_log`, `state`) are tracked. The API is full CRUD with RBAC plus a `simulate` endpoint that records a run.

**API.** `GET /playbooks`, `POST /playbooks`, `PATCH /playbooks/{id}`, `DELETE /playbooks/{id}`, `GET /playbooks/runs`, `POST /playbooks/{id}/simulate`.

**Key files.** `models/playbook.py`, `services/playbook_service.py`, `api/v1/playbooks.py`.

**Status.** 🟢 **Live** (CRUD + simulate). Durable multi-step execution upgrades to Temporal when configured (⚪ planned).

### 5.9 Authentication & Security

**Purpose.** Multi-tenant auth with short-lived access tokens, refresh rotation, and role-based access.

**Mechanism.**

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant FE as React (authStore)
    participant API as FastAPI /auth
    participant R as Redis (jti denylist)

    U->>API: POST /auth/login (email, password)
    API-->>FE: access (15m) + refresh (7d, carries jti)
    FE->>FE: persist tokens (localStorage via Zustand)
    Note over FE: every request → Authorization: Bearer <access>
    FE->>API: GET /signals (access expired)
    API-->>FE: 401
    FE->>API: POST /auth/refresh
    API->>R: is refresh jti denylisted?
    R-->>API: no
    API-->>FE: new access + refresh; previous jti denylisted
    FE->>API: retry original request
    API-->>FE: 200
```

- **Tokens** (`core/security.py`): JWT HS256, `ACCESS_TOKEN_EXPIRE_MINUTES=15`, `REFRESH_TOKEN_EXPIRE_DAYS=7`; refresh tokens carry a `jti`.
- **Refresh denylist** (`services/auth_service.py`): used refresh `jti`s are denylisted in Redis (replay → 401), failing open if Redis is down. Register commits explicitly after flush to avoid a race where a fresh user 401'd on a fast follow-up.
- **Passwords**: bcrypt via passlib. **Google OAuth** (`api/v1/auth.py`): `GET /auth/google` returns a clear 503 when `GOOGLE_CLIENT_ID` is unset instead of redirecting blank.
- **RBAC**: `UserRole` = `owner | admin | manager | sdr | viewer`; team management lives under `/api/v1/org/*`.
- **Hardening**: slowapi rate limiting, per-environment CORS, SQLAlchemy parameterized queries, secrets only via env (never logged), and Swagger gated by `ENABLE_API_DOCS`.

**Auth endpoints.** `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `GET /auth/google` + `GET /auth/google/callback`, `POST /auth/verify-email`, `POST /auth/refresh`.

**Key files.** `core/security.py`, `services/auth_service.py`, `api/v1/auth.py`, `core/dependencies.py`, `core/middleware.py`.

**Status.** 🟢 **Live** (email/password + JWT). 🟡 Google OAuth is credential-gated.

### 5.10 Background Jobs (Celery)

**Purpose.** Run the autonomous loop (ingest, score, reply-check, learn, reset) and offload long work from the request path.

**Mechanism** (`tasks/celery_app.py`). Redis is broker + result backend; UTC; `task_acks_late` + `worker_prefetch_multiplier=1` for safe redelivery. The beat schedule:

```mermaid
flowchart LR
    BEAT["Celery Beat (UTC)"] --> T1["every 15m<br/>schedule_ingestion_for_all_orgs"]
    BEAT --> T2["every 20m<br/>schedule_scoring_for_all_orgs"]
    BEAT --> T3["hourly<br/>schedule_pending_reply_checks"]
    BEAT --> T4["daily 02:00<br/>schedule_outcome_processing"]
    BEAT --> T5["monthly 1st 00:00<br/>reset_monthly_signal_counts"]
    T1 --> ING["fetch + ingest signals"]
    T2 --> SCR["run agent_graph per new signal"]
    T3 --> REP["check engagement replies"]
    T4 --> LRN["learning_agent: re-weight scoring from closed-won/lost"]
    T5 --> RST["reset org signal_count_month"]
```

| Task | Schedule | Effect |
|---|---|---|
| `schedule_ingestion_for_all_orgs` | every 15 min | Dispatch `run_signal_ingestion` per org that has configured sources |
| `schedule_scoring_for_all_orgs` | every 20 min | Run `agent_graph` on new signals; persist scores + intelligence |
| `schedule_pending_reply_checks` | hourly | Advance sent engagements (replies / escalation) |
| `schedule_outcome_processing` | daily 02:00 | `learning_agent` nudges org scoring weights toward features that predicted revenue |
| `reset_monthly_signal_counts` | 1st of month 00:00 | Reset `signal_count_month` for usage/billing |

**The async-correctness fix worth knowing.** Each Celery task runs in a fresh event loop. Reusing the process-wide asyncpg pool bound pooled connections to dead loops and crashed the next task — so `core/database.get_celery_session()` hands out a `NullPool` session (one connection per call), used by all three task modules.

**The learning loop** (`agents/learning_agent.py`): on a closed-won outcome it nudges weights (rate 0.02, capped 0.05–0.50) toward the features that scored high in that signal's `feature_snapshot`; closed-lost nudges them down. Weights are renormalized to 1.0 and an audit log (last 100 entries) is kept in `scoring_config`.

**Key files.** `tasks/celery_app.py`, `tasks/{ingestion,scoring,engagement}_tasks.py`, `agents/learning_agent.py`, `core/database.py`.

**Status.** 🟢 **Live.**

### 5.11 Frontend

**Purpose.** The operator console — a React SPA where reps configure ICP, review scored signals with receipts, approve outreach, and read analytics.

**Mechanism** (`frontend/src/`).

```mermaid
flowchart TB
    Root["main.tsx — QueryClient + Router + Toaster"] --> App["App.tsx — ErrorBoundary + AuthBootstrap"]
    App --> Guest{"isAuthenticated?"}
    Guest -->|no| Pub["/login · /signup (GuestRoute)"]
    Guest -->|yes| Shell["AppShell — Sidebar + TopBar"]
    Shell --> P1["/ — Dashboard (KPIs)"]
    Shell --> P2["/signals — feed + Trigger Ingestion modal"]
    Shell --> P3["/engagement — approval queue"]
    Shell --> P4["/intelligence — receipts & competitive intel"]
    Shell --> P5["/playbooks — CRUD"]
    Shell --> P6["/network — Neo4j warm paths"]
    Shell --> P7["/analytics — Recharts funnel/revenue"]
    Shell --> P8["/integrations — live status matrix"]
    Shell --> P9["/team · /billing · /settings (ICP config)"]
```

- **Routing** (`App.tsx`): `ProtectedRoute` wraps authenticated pages in `AppShell` and redirects to `/login` when unauthenticated; `GuestRoute` does the inverse; `AuthBootstrap` calls `GET /auth/me` on reload to rehydrate the user; a class `ErrorBoundary` catches render errors.
- **State**: Zustand `authStore` (tokens + user + org, persisted to localStorage) for auth; **TanStack Query** for all server state (no Redux). Hooks in `hooks/` (`useSignals`, `useEngagement`, `useAnalytics`, …) wrap the query layer.
- **API client** (`api/client.ts`): an Axios instance with two interceptors — attach `Authorization: Bearer`, and on 401 call `/auth/refresh` then retry (clear + redirect on failure). Per-domain modules in `api/` (`signals.ts`, `engagement.ts`, `intelligence.ts`, …).
- **UI kit**: a shared `components/ui/` design system (Button, Card, Badge, Dialog, Input, Select, Skeleton) in the "Ember" coral/amber palette; charts via Recharts; a `demoMode`/`demoData` layer for credential-free demos.

**Key files.** `frontend/src/{main.tsx,App.tsx}`, `stores/authStore.ts`, `api/client.ts`, `pages/*`, `components/*`, `hooks/*`.

**Status.** 🟢 **Live** — all 11 authenticated surfaces (+ login/signup) wired.

---

## 6. Data Model

PostgreSQL 16 + pgvector. **14 tables** across 4 Alembic migrations. Core relationships:

```mermaid
erDiagram
    organizations ||--o{ users : "has"
    organizations ||--o{ signals : "owns"
    organizations ||--o{ prospects : "owns"
    organizations ||--o{ playbooks : "defines"
    organizations ||--o{ reputation_capital : "tracks"
    signals ||--|| signal_scores : "scored"
    signals ||--|| signal_intelligence : "enriched"
    signals ||--o{ engagements : "drives"
    signals ||--o{ revenue_outcomes : "attributed to"
    engagements ||--o{ revenue_outcomes : "produces"
    users ||--o{ engagements : "approves"
    prospects ||--o{ prospect_memory : "remembers"
    prospects ||--o{ warm_paths : "reachable via"
    playbooks ||--o{ playbook_runs : "executes"

    organizations {
        uuid id PK
        string slug UK
        enum plan
        int signal_count_month
        jsonb icp_config
        jsonb scoring_config
        jsonb crm_config
    }
    users {
        uuid id PK
        uuid org_id FK
        string email UK
        string google_sub UK
        enum role
        bool email_verified
    }
    signals {
        uuid signal_id PK
        uuid org_id FK
        enum platform
        text content
        text url
        string author_handle
        enum engagement_context
        jsonb platform_metadata
        string dedup_hash UK
        enum status
    }
    signal_scores {
        uuid score_id PK
        uuid signal_id FK
        float icp_match_score
        float authority_score
        float intent_probability
        float urgency_weight
        float revenue_potential
        float composite_score
        jsonb feature_snapshot
        jsonb llm_extraction
        jsonb explainability
    }
    signal_intelligence {
        uuid id PK
        uuid signal_id FK
        enum buying_stage_v2
        enum counter_signal_type
        enum hijack_opportunity
        jsonb competitor_mentions
        bool pre_visit
        jsonb receipts
        string suggested_citation
    }
    prospects {
        uuid id PK
        uuid org_id FK
        string author_handle
        enum platform
        string company
        jsonb enrichment_data
    }
    engagements {
        uuid engagement_id PK
        uuid signal_id FK
        uuid org_id FK
        enum action_type
        enum state
        text content_generated
        text content_final
        jsonb guardrail_snapshot
        uuid approved_by FK
    }
    revenue_outcomes {
        uuid outcome_id PK
        uuid signal_id FK
        uuid engagement_id FK
        enum crm_platform
        bool meeting_scheduled
        bool opportunity_created
        decimal revenue_amount
        enum closed_status
    }
    playbooks {
        uuid id PK
        uuid org_id FK
        enum trigger_type
        jsonb trigger_config
        jsonb action_sequence
        bool require_human_approval
    }
    playbook_runs {
        uuid id PK
        uuid playbook_id FK
        uuid signal_id FK
        enum state
        jsonb execution_log
    }
    reputation_capital {
        uuid id PK
        uuid org_id FK
        enum platform
        string community
        string account_handle
        float health_score
        datetime cooldown_until
    }
    prospect_memory {
        uuid id PK
        uuid prospect_id FK
        enum memory_type
        text content
        string mem0_id
    }
    warm_paths {
        uuid id PK
        uuid prospect_id FK
        int path_length
        float strength_score
    }
    webhook_deliveries {
        uuid id PK
        string provider
        string delivery_id
        string event_type
    }
```

**Signal status lifecycle** (`SignalStatus`):

```mermaid
stateDiagram-v2
    [*] --> new: ingest_signal
    new --> scored: agent_graph + store score
    scored --> queued: engagement created
    queued --> executed: engagement sent
    new --> ignored: manual ignore / noise
    scored --> ignored
    ignored --> [*]
    executed --> [*]
```

**Migrations** (`backend/alembic/versions/`):

| Revision | Adds |
|---|---|
| `001_initial_schema` | Core: organizations, users, signals, signal_scores, prospects, engagements, revenue_outcomes (+ pgvector) |
| `002_market_intelligence_layer` | signal_intelligence, playbooks, playbook_runs, reputation_capital, prospect_memory, warm_paths (+ score explainability) |
| `003_add_hn_github_platforms` | Extends the `platform_type` enum with `hackernews` + `github` |
| `004_webhook_dedupe_and_guardrail` | `webhook_deliveries` table + `engagements.guardrail_snapshot` column |

**Notable design choices.** `signal_scores` and `signal_intelligence` are strict **1:1** with `signals` (unique `signal_id`) — and upserted, not inserted, so re-scoring never duplicates. `feature_snapshot`/`explainability` make every score auditable. `webhook_deliveries` is a standalone idempotency log (`UNIQUE(provider, delivery_id)`) with no FK by design — it must accept any provider. `prospects` are upserted with a deterministic `uuid5` so re-ingest and demo re-seeds stay idempotent.

> **Note:** the `Signal.content_embedding` `vector(1536)` column is defined in the schema but commented out in the ORM model for local dev where the pgvector extension may be absent — re-enable it where pgvector is installed for semantic search/dedup.

---

## 7. External Integrations Matrix

Every integration is gated by an `is_configured()` check and surfaced live at `GET /api/v1/integrations/status` (which drives the Integrations page's "Coming Soon" cards). Status legend: 🟢 **Live** · 🟡 **Credential-gated** (wired, needs a key) · ⚪ **Planned/Stub** (code present, not on the core path).

| Integration | Purpose | File | Env gate | Status |
|---|---|---|---|---|
| **HackerNews** | Primary signal ingestion (Firebase REST) | `integrations/hackernews.py` | none | 🟢 Live |
| **GitHub Issues** | Signal ingestion from repo issues | `integrations/github.py` | `GITHUB_TOKEN` (optional, raises rate limit) | 🟢 Live |
| **Anthropic Claude** | Intent classification + message drafting | `core/llm.py` | `ANTHROPIC_API_KEY` | 🟢 Live (key required) |
| **SMTP / Mailpit** | Default email delivery | `integrations/email_provider.py` | `SMTP_HOST/PORT` (Mailpit in Docker) | 🟢 Live |
| **Neo4j** | Warm-path prospect graph | `integrations/neo4j_client.py` | `NEO4J_URI` + creds (set in Docker) | 🟢 Live (Docker) |
| **Reddit** | Ingestion (public) / posting (PRAW) | `integrations/reddit.py` | `REDDIT_CLIENT_ID/SECRET` | 🟡 Public path opportunistic; posting gated |
| **SendGrid** | Email delivery (preferred when keyed) | `integrations/sendgrid.py` | `SENDGRID_API_KEY`, `SENDGRID_FROM_EMAIL` | 🟡 Gated (falls back to SMTP) |
| **Google OAuth** | Social sign-in | `api/v1/auth.py` | `GOOGLE_CLIENT_ID/SECRET` | 🟡 Gated |
| **HubSpot** | CRM sync + revenue attribution | `integrations/hubspot.py` | `HUBSPOT_API_KEY` | 🟡 Gated |
| **Salesforce** | CRM sync + revenue attribution | `integrations/salesforce.py` | `SALESFORCE_*` | 🟡 Gated |
| **Calendly** | Meeting booking + webhook attribution | `api/v1/calendly.py`, `integrations/calendly_client.py` | `CALENDLY_*` (`WEBHOOK_SIGNING_KEY`) | 🟡 Gated (receiver live) |
| **Apify** | Web/LinkedIn/company enrichment | `integrations/apify_client.py` | `APIFY_API_TOKEN` | 🟡 Gated |
| **LangSmith** | LLM/agent tracing | `integrations/langsmith_client.py` | `LANGCHAIN_API_KEY` + `LANGCHAIN_TRACING_V2` | 🟡 Gated |
| **Braintrust** | Pre-send message eval gate | `integrations/braintrust_client.py` | `BRAINTRUST_API_KEY` | 🟡 Gated (local rubric is the live fallback) |
| **Mem0** | Long-term prospect memory | `integrations/mem0_client.py` | `MEM0_API_KEY` | 🟡 Gated (local fallback) |
| **Azure OpenAI** | LLM fallback when Anthropic absent | `core/llm.py` | `AZURE_OPENAI_*` | ⚪ Fallback path |
| **Cohere** | Embeddings / rerank (alt. to pgvector) | `integrations/cohere_client.py` | `COHERE_API_KEY` | ⚪ Planned |
| **Temporal** | Durable workflow orchestration | `integrations/temporal_client.py` | `TEMPORAL_ADDRESS/API_KEY` | ⚪ Planned |

---

## 8. How to Use It

### 8.1 Run the whole stack (Docker — recommended)

```bash
# from the repo root, with a .env present (cp .env.example .env)
docker compose up --build -d
docker compose ps
```

The backend auto-runs migrations and (with `SEED_DEMO_DATA=true`) seeds a demo workspace.

| Surface | URL |
|---|---|
| Frontend | http://localhost:3000 |
| Backend API | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Health check | http://localhost:8000/health |
| Mailpit inbox (sent drafts) | http://localhost:8025 |
| Neo4j browser | http://localhost:7474 |

**Demo login:** `demo@foresignal.io` / `demo1234` (workspace "Acme SaaS Inc.").

> Host ports for Postgres (`55432`) and Redis (`6380`) are remapped to avoid local clashes; override via `POSTGRES_HOST_PORT` / `REDIS_HOST_PORT`. To wipe the DB volume during dev: `docker compose down -v`.

### 8.2 Run locally without Docker

```bash
docker compose up -d postgres redis neo4j mailpit       # infra only
python -m venv venv && source venv/bin/activate
pip install -r backend/requirements.txt
cd backend && alembic upgrade head && python scripts/seed_demo_data.py
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload # API
celery -A app.tasks.celery_app worker --loglevel=info    # worker (separate shell)
celery -A app.tasks.celery_app beat --loglevel=info      # beat   (separate shell)
cd ../frontend && npm install && npm run dev -- --port 3000
```

### 8.3 The operator journey (UI → API → effect)

1. **Settings** → define the ICP: keywords, `hn_keywords`, `hn_feeds`, `github_repos`, `subreddits`. *(`PATCH /api/v1/org` — without these, scheduled ingestion has nothing to match.)*
2. **Signals → Trigger Ingestion** → pick sources + terms and run it now. *(`POST /api/v1/signals/ingest` → enqueues `run_signal_ingestion`.)* Signals also flow in automatically every 15 min.
3. **Signals** → review the scored feed; open a signal to see the composite score breakdown and **receipts** (exact quotes). *(`GET /api/v1/signals`, `GET /api/v1/signals/{id}`, `GET /api/v1/scoring/signals/{id}/score`.)*
4. **Engagement** → the approval queue (highest score first). Read the AI draft + guardrail verdict, edit if needed, **Approve** or **Reject**, then **Send** (which emails you the final draft + source link to post). *(`/engagement/queue`, `/engagement/{id}/approve|reject`, `/engagement/{id}/send`.)*
5. **Intelligence / Network / Analytics** → competitive receipts, warm paths, and the signal→meeting→revenue funnel. *(`/intelligence/*`, `/network/overview`, `/analytics/*`.)*
6. **Revenue** flows back automatically when Calendly fires `invitee.created` and CRM sync runs.

### 8.4 API at a glance

Everything is under `/api/v1/`; `GET /health` is at the root. Swagger (`/docs`) is the always-current contract. Representative endpoints by domain:

| Domain (prefix) | Key endpoints |
|---|---|
| `auth` | `POST /register` · `POST /login` · `GET /me` · `POST /refresh` · `GET /google` |
| `org` | `GET /` · `PATCH /` · `GET /members` · `POST /invite` · `PATCH /members/{id}/role` |
| `signals` | `GET /` · `GET /stats` · `GET /{id}` · `POST /ingest` · `PATCH /{id}/ignore` |
| `scoring` | `POST /signals/{id}/score` · `GET /signals/{id}/score` · `PATCH /org/scoring-config` |
| `engagement` | `GET /queue` · `GET /` · `POST /` · `PATCH /{id}/approve\|reject\|reply` · `POST /{id}/send` |
| `analytics` | `GET /dashboard` · `GET /funnel` · `GET /platforms` · `GET /model-performance` · `GET\|POST /outcomes` |
| `intelligence` | `GET /overview` · `GET /receipts` · `GET /heatmap` |
| `playbooks` | `GET /` · `POST /` · `PATCH /{id}` · `DELETE /{id}` · `GET /runs` · `POST /{id}/simulate` |
| `network` | `GET /overview` · `GET\|POST /prospects/{id}/memory` |
| `crm` | `POST /{salesforce\|hubspot}/connect` · `GET /status` · `POST /sync` |
| `billing` | `GET /plan` · `POST /upgrade` · `GET /invoices` |
| `calendly` | `POST /webhook` (HMAC-verified) |
| `integrations` | `GET /status` · `GET /auth-providers` |

---

## 9. Configuration & Environment

All config is `backend/app/core/config.py` (Pydantic `Settings`, read from a root-level `.env`). Missing optional keys degrade gracefully — they never crash the app.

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

**Capability unlocks** (add keys to activate the matching 🟡 feature in §7):

| Capability | Variables |
|---|---|
| LLM | `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL`, Azure `AZURE_OPENAI_*`, `AI_PROVIDER` |
| Ingestion | `GITHUB_TOKEN` (optional), `REDDIT_CLIENT_ID/SECRET`, `APIFY_API_TOKEN` |
| Email | `EMAIL_PROVIDER` (`auto`/`smtp`/`sendgrid`), `SMTP_HOST/PORT/...`, `SENDGRID_API_KEY`, `SENDGRID_FROM_EMAIL` |
| OAuth | `GOOGLE_CLIENT_ID/SECRET`, `GOOGLE_REDIRECT_URI` |
| Graph / memory | `NEO4J_URI/USERNAME/PASSWORD`, `MEM0_API_KEY` |
| Scheduling / revenue | `CALENDLY_CLIENT_ID/SECRET`, `CALENDLY_WEBHOOK_SIGNING_KEY` |
| Observability / eval | `LANGCHAIN_API_KEY`, `LANGCHAIN_TRACING_V2`, `BRAINTRUST_API_KEY` |
| Workflows / NLP | `TEMPORAL_ADDRESS/NAMESPACE/API_KEY`, `COHERE_API_KEY` |
| App | `APP_ENV`, `DEBUG`, `ENABLE_API_DOCS`, `CORS_ORIGINS`, `FRONTEND_URL`, `API_URL` |

> **Model note.** `ANTHROPIC_MODEL` defaults to `claude-3-5-sonnet-latest` *in code*, but the running deployment overrides it via `.env` to a current model (e.g. `claude-sonnet-4-6`) — the older default was deprecated by Anthropic. Set this explicitly in `.env`.
>
> **Email note.** `EMAIL_PROVIDER` defaults to `auto` in code, but `docker-compose.yml` sets it to `smtp`, so the Docker stack delivers to **Mailpit** (`:8025`) out of the box — no email keys needed for local dev.

---

## 10. Appendix: Key File Map

```text
backend/app/
├── main.py                     # FastAPI app factory, middleware, /health
├── core/
│   ├── config.py               # all env vars (Pydantic Settings)
│   ├── database.py             # async engine + get_db + get_celery_session (NullPool)
│   ├── llm.py                  # unified Claude/Azure adapter (generate_text)
│   ├── security.py             # JWT (HS256) + bcrypt
│   ├── dependencies.py         # get_current_user, RBAC deps
│   └── middleware.py           # request-id, JSON logging, CORS
├── api/v1/
│   ├── router.py               # mounts the 13 routers
│   └── {auth,admin,signals,scoring,engagement,analytics,crm,
│        billing,calendly,integrations_status,intelligence,playbooks,network}.py
├── services/                   # business logic (signal, scoring, engagement,
│                               #   intelligence, network, playbook, crm, billing, analytics, auth)
├── agents/
│   ├── graph.py                # LangGraph build + run_agent_pipeline + scoring/strategy/message nodes
│   ├── state.py                # ForesignalState TypedDict
│   └── {signal,research,intent,strategy,message,learning}_agent.py
├── models/                     # 13 model files → 14 tables (see §6)
├── tasks/
│   ├── celery_app.py           # Celery config + beat schedule
│   └── {ingestion,scoring,engagement}_tasks.py
├── integrations/               # one client per external service (see §7)
└── alembic/versions/           # 001–004 migrations

frontend/src/
├── main.tsx / App.tsx          # root, routing, guards, error boundary
├── api/{client.ts, ...}        # Axios + per-domain modules
├── stores/{authStore,uiStore}.ts
├── hooks/                      # TanStack Query hooks
├── pages/                      # 13 page files (11 app surfaces + login/signup)
└── components/{layout,signals,engagement,analytics,ui,auth}/

scripts/ (backend)
├── seed_demo_data.py           # demo workspace + user + sample data
├── backfill_neo4j_graph.py     # prospect-graph backfill
└── smoke_e2e.py                # 21-step end-to-end smoke check
```

**Related reading:** [README.md](../README.md) · [product-architecture.md](product-architecture.md) · [workflow-diagram.md](workflow-diagram.md) · [change-report.md](change-report.md) · [TESTING_MANUAL.md](../TESTING_MANUAL.md) · [INGESTION_TEST_GUIDE.md](../INGESTION_TEST_GUIDE.md)
