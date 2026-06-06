# Foresignal — Change Report (since GitHub pull)

> **Generated:** 2026-06-06
> **Baseline:** the single commit in this repo — `7aa90d7 "Fix: gitignore files paths"` (2026-04-29).
> Every change described below is **uncommitted working-tree state** on top of that commit, reconstructed from the local Git diff, the file modification timestamps, and the prior working sessions (May 17 → June 6, 2026).

---

## 0. How to read this report

- The raw `git diff --stat` looks enormous (~18k insertions / ~16k deletions across 59 files) because **every touched file was also re-saved with CRLF line endings**, which doubles the diff. That CRLF churn is noise.
- But underneath the noise there is **substantial real work**. Measured with `git diff --cached --ignore-all-space`, the actual change is **+8,880 / −336 lines across 89 files** — see the quantitative breakdown in §0.1.
- This report is organized by **date → why → what changed in code**, so it tracks intent, not whitespace.
- Authoritative companion docs already in the repo: [docs/session-report.md](session-report.md) (full phase narrative) and [docs/bug-ledger.md](bug-ledger.md) (every bug with file/line + fix).

### 0.1 Quantitative view (whitespace-ignored, vs. baseline commit)

| Bucket | Files | Real lines |
|---|---|---|
| **Brand-new files** | 33 | **+5,955** |
| **Edits to pre-existing files** | 56 | **+2,925 / −336** |
| **Total real change** | 89 | **+8,880 / −336** |

Of the new files: ~1,500 lines are documentation/PDF text (arch report script, session/bug/audit docs, testing guides), **~513 lines are new tests** (6 test files), and the rest is new application code (HackerNews/GitHub/email clients, Calendly webhook, Neo4j backfill, smoke script, migrations).

Largest **real** edits to original code:

| File | +/− | What |
|---|---|---|
| `frontend/src/pages/PlaybooksPage.tsx` | +389 / −29 | wired Playbooks CRUD UI |
| `frontend/src/pages/NetworkPage.tsx` | +280 / −5 | live Neo4j graph stats / warm paths |
| `backend/app/integrations/reddit.py` | +242 | added `PublicRedditClient` (JSON → PullPush fallback) |
| `backend/app/tasks/ingestion_tasks.py` | +210 / −35 | multi-source dispatch + Neo4j sync |
| `backend/app/agents/research_agent.py` | +138 / −2 | scoring/research pipeline fixes |
| `backend/app/integrations/apify_client.py` | +114 / −3 | handling for the dead Reddit actor |
| `frontend/src/pages/SignalsPage.tsx` | +99 / −31 | **live "Trigger Ingestion" modal** (source toggles, subreddits, keywords) |
| `backend/app/integrations/sendgrid.py` | +79 / −105 | refactored to delegate to `email_provider` (net shrink) |
| `frontend/src/api/intelligence.ts` | +102 / −2 | typed new intelligence endpoints |
| `frontend/src/pages/SettingsPage.tsx` | +97 / −3 | ICP config (HN/GitHub keywords, subreddits) |

---

## Timeline at a glance

| Date | Theme | Output |
|---|---|---|
| 2026-04-29 | Baseline commit | `Fix: gitignore files paths` (only commit in history) |
| 2026-05-17 → 05-18 | **Analysis only** (no code change) | Architecture report, gap analysis, integration-status report, competitive dossier (PDFs) + `generate_arch_report.py` |
| 2026-06-02 → 06-04 | **Build-up Phases 1–10** | New integrations, infra services, ~29 bug fixes, migrations, `session-report.md`, `bug-ledger.md`, `frontend-audit.md` |
| 2026-06-05 | **Manual + UI test pass** | `TESTING_MANUAL.md`, Chrome-extension UI verification of ingestion |
| 2026-06-06 | **Ingestion hardening + docs** | `hackernews.py` rework, `INGESTION_TEST_GUIDE.md`, ICP helper scripts |

---

## 1. 2026-05-17 / 05-18 — Codebase analysis (documentation only)

**Why:** The project had been pulled but never run or understood end-to-end. The first task was to read the whole codebase and produce reference material before touching anything.

**What was produced (no application code changed):**
- `generate_arch_report.py` — script that emits the architecture write-up.
- `Foresignal_TechDocs_v2.1-1.pdf` — full technical/architecture documentation.
- `Foresignal_Gap_Analysis_v2.1.pdf` — feature gap analysis (built vs. stubbed vs. missing).
- `Foresignal_Integration_Status_Report.pdf` — per-integration functional/stub status.
- `Competitive Intelligence Dossier… (May 2026).pdf` — market positioning reference.

These are untracked deliverables sitting in the repo root; they establish the baseline understanding the later build relied on.

---

## 2. 2026-06-02 → 06-04 — Phased build-up (the bulk of the change)

**Why:** Move Foresignal from "scaffolded but never booted" to "working multi-service stack with live signals, real Claude scoring, full engagement loop, revenue attribution, and passing integration tests." The Reddit/Apify ingestion path was dead, several SaaS API keys had rotted, and there was almost no test coverage.

The work ran in 10 phases plus a cleanup sprint. Below is what actually changed in code, grouped by area. (Phase-by-phase prose: [session-report.md](session-report.md). Per-bug detail with line numbers: [bug-ledger.md](bug-ledger.md).)

### 2.1 New files (built from scratch)

| File | Purpose |
|---|---|
| `backend/app/integrations/hackernews.py` | HackerNews ingest client (public Firebase REST API; no auth) — **replacement for dead Reddit/Apify ingestion** |
| `backend/app/integrations/github.py` | GitHub Issues ingest client (REST API, 60 req/hr keyless) — second free ingestion source |
| `backend/app/integrations/email_provider.py` | Provider-agnostic email module (`auto` mode: SendGrid → SMTP fallback) |
| `backend/app/api/v1/calendly.py` | Calendly webhook receiver with HMAC validation + multi-strategy revenue attribution |
| `backend/app/models/webhook_delivery.py` | `webhook_deliveries` table — generic webhook idempotency log |
| `backend/alembic/versions/003_add_hn_github_platforms.py` | Migration: adds `hackernews` + `github` to the platform enum |
| `backend/alembic/versions/004_webhook_dedupe_and_guardrail.py` | Migration: `webhook_deliveries` table + `engagements.guardrail_snapshot` column |
| `backend/scripts/backfill_neo4j_graph.py` | Idempotent prospect-graph backfill into Neo4j |
| `backend/scripts/smoke_e2e.py` | 21-step end-to-end smoke check |
| `backend/pytest.ini`, `backend/tests/conftest.py` | Test config + real-HTTP fixtures |
| `backend/tests/test_auth.py`, `test_signals.py`, `test_engagement.py`, `test_calendly_webhook.py`, `test_playbooks.py` | 27 new integration tests |
| `docs/session-report.md`, `docs/bug-ledger.md`, `docs/frontend-audit.md` | Build documentation |

### 2.2 Infrastructure — `docker-compose.yml`

**Why:** the stack wouldn't boot cleanly and lacked an email sink and a graph DB.
- Added **Mailpit** (local SMTP catcher + inbox at `:8025`) and **Neo4j** (`5-community` + APOC, browser `:7474`, Bolt `:7687`).
- Fixed the migration race: Celery worker/beat all ran `alembic upgrade head` in parallel and collided on `alembic_version`. Gave them `entrypoint: []` and `depends_on: backend (service_healthy)` so **only the backend runs migrations**.
- Injected `NEO4J_URI`, `EMAIL_PROVIDER`, `SMTP_HOST/PORT` env onto backend + celery (previously only on backend).

### 2.3 Ingestion pipeline (biggest functional change)

**Why:** Apify's Reddit actor returns 404 and Reddit now 403-blocks unauthenticated server reads, so the original ingest path produced nothing real.
- `backend/app/tasks/ingestion_tasks.py` — multi-source dispatch across HN/GitHub/Reddit; fires `sync_signal_to_neo4j` per ingest.
- `backend/app/integrations/reddit.py` — added `PublicRedditClient` (unauth JSON → PullPush fallback), kept for when creds appear.
- `backend/app/integrations/apify_client.py` — adjusted around the dead actor.
- `backend/app/models/signal.py` / `schemas/signal.py` — `PlatformType` extended with `hackernews`, `github`.
- `backend/app/services/signal_service.py` — Prospect upsert on ingest + `signal_count_month` counter bump (was always 0).

### 2.4 Async/Celery correctness — `backend/app/core/database.py`

**Why:** each Celery task ran in a fresh event loop but reused the process-wide asyncpg pool; pooled connections were bound to dead loops and crashed the next task.
- Added `get_celery_session()` (NullPool, one connection per call).
- Applied it in `tasks/ingestion_tasks.py`, `scoring_tasks.py`, `engagement_tasks.py`.

### 2.5 Scoring + intelligence (LangGraph + Claude)

**Why:** `claude-3-5-sonnet-latest` was deprecated by Anthropic, blocking the whole scoring path.
- Model switched to `claude-sonnet-4-6` (in `.env`; `config.py` gained the setting).
- `backend/app/agents/graph.py`, `research_agent.py` — pipeline ran end-to-end; minor logic fixes (graph.py is effectively a 2-line real change).
- `backend/app/schemas/intelligence.py` — schema additions for receipts/overview.

### 2.6 Engagement + email delivery

- `backend/app/services/engagement_service.py` — replaced the `DELIVERY STUB` with a real notification send; persists full `guardrail_snapshot` (Braintrust/local-rubric verdict) into a new JSONB column.
- `backend/app/models/engagement.py` — added `guardrail_snapshot`.
- `backend/app/integrations/sendgrid.py` — refactored so all five helpers call `email_provider.send_email` (SendGrid key was dead → falls back to Mailpit).

### 2.7 Revenue loop — Calendly webhook

**Why:** the endpoint simply didn't exist. Built `POST /api/v1/calendly/webhook` with HMAC validation, multi-strategy attribution (tracking → UTM → Q&A → email fallback), `invitee.created/canceled` → `RevenueOutcome`, and graceful 200s so Calendly doesn't retry-thrash. Registered in `api/v1/router.py`. Idempotency via the new `webhook_deliveries` table.

### 2.8 Network / graph — Neo4j + Mem0

- `backend/app/integrations/neo4j_client.py` — added `list_warm_paths()`, `overview_counts()`; fixed `is_configured()` and a cartesian-product Cypher warning.
- `backend/app/services/network_service.py` — wired live Neo4j stats + warm paths; fixed Mem0 ID extraction (4 response shapes) and added a `q` search param.

### 2.9 Auth hardening

- `backend/app/core/security.py` — `jti` added to refresh tokens.
- `backend/app/services/auth_service.py` — Redis-backed refresh-token denylist (replay → 401, fail-open on Redis outage); explicit `db.commit()` after register flush (fixed a race where new users 401'd on fast follow-up calls).
- `backend/app/api/v1/auth.py` — Google OAuth now returns a clear 503 when `client_id` is empty instead of redirecting blank.

### 2.10 Analytics, billing, playbooks

- `backend/app/services/analytics_service.py` — clamped funnel conversion rates to ≤100% (had shown "Meetings 400%").
- `backend/app/services/playbook_service.py` + `api/v1/playbooks.py` — full **CRUD** (create/patch/delete with RBAC); set `completed_at` on simulate.

### 2.11 Frontend updates

| File | Change |
|---|---|
| `components/signals/SignalCard.tsx` | HN + GitHub platform badges/labels |
| `pages/PlaybooksPage.tsx` | wired to new Playbooks CRUD (largest real frontend change) |
| `pages/NetworkPage.tsx` | live Neo4j graph stats / warm paths |
| `pages/SignalsPage.tsx`, `SettingsPage.tsx`, `IntelligencePage.tsx`, `BillingPage.tsx`, `EngagementPage.tsx` | aligned to new backend fields/endpoints |
| `api/intelligence.ts`, `signals.ts`, `settings.ts`, `engagement.ts`, `client.ts`, `auth.ts` | typed for new platforms/params |
| `hooks/useIntelligence.ts`, `lib/demoData.ts`, `lib/demoMode.ts`, `types/index.ts`, `components/engagement/ApprovalCard.tsx`, `components/auth/GoogleOAuthButton.tsx` | supporting updates |

### 2.12 Seed data

- `backend/scripts/seed_demo_data.py` — `ON CONFLICT (org_id, author_handle, platform)` → `ON CONFLICT (id)` (matches deterministic UUID5 so re-seeding is idempotent); added `hn_keywords`, `hn_feeds`, `github_repos`, `github_keywords` to demo `icp_config`.

**Bug scorecard from this build:** 29 fixed (13 inline, 13 in cleanup, 3 in QA), 6 deferred credential-dependent, 12 deferred polish/tuning, 0 functional gaps remaining. Full detail: [bug-ledger.md](bug-ledger.md).

---

## 3. 2026-06-05 — Run, module audit, manual + live-ingestion debugging

This day is reconstructed from the conversation transcripts (it predates and motivated several June-6 fixes). Sequence of actual requests and resulting work:

1. **"Run the application. Make a comprehensive module-wise report of what's working vs. yet to be built."** → produced `docs/frontend-audit.md`; brought the stack up and shared the access URLs (`:3000`, `:8000`, etc.).
2. **"Create a testing manual for all features (full cycle)."** → `TESTING_MANUAL.md` (542 lines).
3. **Live-ingestion debugging loop** (the bulk of the evening):
   - Checked for duplicate running app instances; rebuilt/restarted containers so fixes went live.
   - Triggered ingestion for **Client A (Northwind)** and **Client B (Vertex)** after setting ICP — **signals didn't appear**. This drove the **"Trigger Ingestion" modal** work in `SignalsPage.tsx` (source toggles, subreddits, keyword fields) and the ICP wiring in `SettingsPage.tsx`.
   - **"HackerNews returns no signals despite many keywords — find and fix the bug."** Root cause was the keyword/ICP fallback path (a typed `keywords` value overrides stored `hn_keywords`; blank fields + empty ICP → HN fetches nothing). This is what triggered the **June-6 rework of `hackernews.py`** and the dedicated `INGESTION_TEST_GUIDE.md`.
   - Asked for a **fix-and-verify plan for the Neo4j / Apify / LangSmith** issues.
4. **"Use the Chrome to verify ingestion works from the UI."** → drove the running frontend with the browser extension to confirm ingestion end-to-end (not just via API).

---

## 4. 2026-06-06 — Ingestion hardening + focused docs

**Why:** ingestion was the riskiest path; tightened the HN client and wrote a focused debug guide.
- `backend/app/integrations/hackernews.py` — reworked (feed selection, keyword filtering, comment expansion).
- `INGESTION_TEST_GUIDE.md` — click-by-click HN + Reddit ingestion smoke/debug guide (Client B walkthrough, worker-log verification, debugging matrix).
- ICP helper scripts in repo root / `backend/`: `update_icp.py`, `update_icp.sql`, `check_icp.py` — set/verify an org's ICP keywords so HN ingestion has terms to match.

---

## 5. Net effect vs. the pulled baseline

| Dimension | Baseline (Apr 29) | Now (Jun 6) |
|---|---|---|
| Boots end-to-end | No | Yes — 8 services up (frontend, backend, Mailpit, Neo4j, Postgres, Redis, celery worker, celery beat) |
| Working ingestion sources | Reddit/Apify (dead) | HackerNews + GitHub (live, free), Reddit path ready for creds |
| Scoring | Blocked (deprecated model) | Live with `claude-sonnet-4-6` |
| Email | Dead SendGrid key | Provider-agnostic, Mailpit by default |
| Revenue attribution | No Calendly endpoint | Full webhook → `RevenueOutcome` loop |
| Graph network | Postgres-only legacy view | Live Neo4j graph + backfill |
| Tests | 5 unit tests | 32 passing + 21-step E2E smoke |
| Migrations | 001 | + 003, 004 |

---

## 6. Caveats

- **Nothing here is committed.** All of the above lives in the working tree on top of `7aa90d7`. A `git commit` is needed to preserve it.
- **CRLF noise:** committing as-is will record large whitespace-only diffs on many files. Consider a `.gitattributes` (`* text=auto`) / line-ending normalization pass before committing so the history reflects real changes.
- **Deferred (credential-dependent):** Reddit API creds, GitHub PAT, LangSmith, Braintrust, HubSpot, Salesforce — all graceful-degrade; wired but inactive.
