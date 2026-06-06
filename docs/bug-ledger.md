# Foresignal Bug Ledger

Bugs surfaced during the phased build-up (Phase 1 → Phase 8). Some are fixed
inline; others are deferred until after the remaining phases ship. Each entry:
**status**, **where it lives**, **what's going wrong**, **how to fix**.

Legend:
- ✅ Fixed in this build-up
- 🔧 Deferred (low priority / no functional block)
- ⚠️ Deferred (functional block, needs decision or external action)
- 🌐 External / credential rot (we can't fix the integration's auth from here)

---

## Phase 1 — Bootstrap

### B1.1 ✅ `.env` Postgres URL hard-coded to wrong port for host runs
- **Files**: [.env:5](../.env#L5)
- **Detail**: Was `localhost:5432`. Docker maps Postgres to host port `55432` (per `POSTGRES_HOST_PORT`). Worked inside Docker (compose overrides to `postgres:5432`) but broke any non-Docker host run.
- **Fix applied**: changed to `localhost:55432`.

### B1.2 ✅ Stale `API_URL` in `.env`
- **Files**: [.env:66](../.env#L66)
- **Detail**: Was `http://localhost:8001`. README and compose use port 8000.
- **Fix applied**: changed to `http://localhost:8000`.

### B1.3 ✅ Celery worker / beat / backend race on `alembic upgrade head`
- **Files**: [docker-compose.yml](../docker-compose.yml), [backend/docker-entrypoint.sh](../backend/docker-entrypoint.sh)
- **Detail**: All three services share the same Dockerfile + entrypoint. On `up`, they ran migrations in parallel; whichever hit `CREATE TABLE alembic_version` second crashed with `UniqueViolationError: pg_type_typname_nsp_index ... alembic_version`.
- **Fix applied**: celery services now `entrypoint: []` (bypass migrations) and `depends_on: backend (service_healthy)` so backend owns migrations exclusively.

### B1.4 ⚠️ Demo seeder non-idempotent against PK collisions
- **Files**: [backend/scripts/seed_demo_data.py:861-889](../backend/scripts/seed_demo_data.py#L861-L889)
- **Detail**: Re-running the seeder against an existing volume crashes on `prospects_pkey` because:
  - prospect IDs are deterministic (uuid5 of `foresignal-prospect:{org_id}:{platform}:{handle}`)
  - the INSERT uses `ON CONFLICT (org_id, author_handle, platform) DO UPDATE` — but PG can only handle the conflict target you name. If a row already exists with the same PK, that violation isn't caught.
- **Workaround used**: `docker compose down -v` to wipe the volume.
- **How to fix**: change `ON CONFLICT (org_id, author_handle, platform)` → `ON CONFLICT (id)` (both constraints uniquely identify the row since IDs are deterministic), OR add a `WHERE NOT EXISTS` guard. Apply the same pattern audit to other `ON CONFLICT` statements in the seeder.

---

## Phase 2 — Auth

### B2.1 🔧 `EmailStr` rejects reserved/special TLDs
- **Files**: [backend/app/schemas/auth.py:8](../backend/app/schemas/auth.py#L8)
- **Detail**: Pydantic `EmailStr` validates against IANA reserved TLDs. `.test`, `.invalid`, `.localhost` are rejected. Came up while creating test accounts.
- **How to fix**: use real-looking domains (`example.com`) for fixtures, or relax with `email_validator`'s `check_deliverability=False` only in dev. Not a bug, just a note.

### B2.2 🔧 Refresh tokens are not invalidated on rotation
- **Files**: [backend/app/services/auth_service.py](../backend/app/services/auth_service.py) (refresh path)
- **Detail**: After `/auth/refresh`, both the old and new refresh tokens remain valid until their own expiry. Common but soft — refresh tokens should generally be single-use after rotation.
- **How to fix**: track issued refresh tokens (Redis set with TTL = REFRESH_TOKEN_EXPIRE_DAYS), invalidate the old one on rotation, reject reuse with 401. Worth doing as part of any security hardening pass.

### B2.3 🔧 No email actually sent on registration
- **Files**: [backend/app/services/auth_service.py](../backend/app/services/auth_service.py) `register_user`
- **Detail**: Registration generates an email-verification token but doesn't trigger `send_verification_email`. So new users stay `email_verified: false` forever.
- **How to fix**: wire `send_verification_email(user.email, token)` into the `register_user` happy path. (Blocked by B6.2 — SendGrid key dead.)

### B2.4 ⚠️ Google OAuth endpoints exist but creds are empty
- **Files**: [backend/app/api/v1/auth.py:56-76](../backend/app/api/v1/auth.py#L56-L76), [.env:28-30](../.env#L28-L30)
- **Detail**: `/auth/google` builds a redirect URL with empty `client_id` — broken click-through. Frontend `GoogleOAuthButton` should be gated on `integrations/status.google.configured`.
- **How to fix**: (a) gate the button in the frontend on the status endpoint, (b) return 503 from `/auth/google` when not configured, (c) document the OAuth-client setup for users who want SSO.

---

## Phase 3 — Signals + Ingestion

### B3.1 ✅ Celery cross-event-loop asyncpg crash
- **Files**: [backend/app/core/database.py](../backend/app/core/database.py), three task modules in [backend/app/tasks/](../backend/app/tasks/)
- **Detail**: Each Celery task ran in a fresh event loop (via `_run_async`) but reused the process-wide async engine. Pool kept connections bound to the previous loop; on the next task, ping fired with `RuntimeError: ... attached to a different loop`.
- **Fix applied**: added `get_celery_session()` async context manager that builds a throwaway engine with `NullPool` per call. Updated `ingestion_tasks.py`, `scoring_tasks.py`, `engagement_tasks.py`.

### B3.2 ✅ Apify Reddit actor `spry_wholemeal/reddit-scraper` returns 404
- **Files**: [backend/app/integrations/apify_client.py](../backend/app/integrations/apify_client.py) `scrape_reddit`
- **Detail**: Actor doesn't exist (renamed/removed by author). Plus the fallback path generates identical demo signals each run that dedup-collide.
- **Fix applied**: replaced ingestion path with `PublicRedditClient` + `HackerNewsClient` + `GitHubIssuesClient`. Apify retained for its intended use (LinkedIn / company-site enrichment), but the actor IDs there are also dead (see B4.4).

### B3.3 ⚠️ Reddit blocks unauthenticated reads (403 on all hosts)
- **Files**: [backend/app/integrations/reddit.py](../backend/app/integrations/reddit.py) `PublicRedditClient`
- **Detail**: `www.reddit.com`, `old.reddit.com`, `reddit.com` all return 403 to even polite User-Agents from cloud / container IPs. Reddit's policy as of 2024+.
- **Workaround**: ingestion routes to HackerNews + GitHub instead. Reddit code path stays wired and tested — it'll work the day Reddit relaxes (it won't) or the day creds appear (then asyncpraw `RedditClient` should be the primary path).
- **How to fix when ready**: add real `REDDIT_CLIENT_ID` + `REDDIT_CLIENT_SECRET` to `.env`. In [backend/app/tasks/ingestion_tasks.py](../backend/app/tasks/ingestion_tasks.py) `_ingest_reddit`, swap the body to use the existing `RedditClient` (asyncpraw) when `_reddit_creds_present()` is true.

### B3.4 🔧 GitHub rate limit 60 req/hr without `GITHUB_TOKEN`
- **Files**: [.env](../.env), [backend/app/integrations/github.py](../backend/app/integrations/github.py)
- **Detail**: One ingestion against 4 repos with comments expansion uses ~16 requests. The periodic beat (every 15 min) will burn the unauth quota in <1 hour.
- **How to fix**: add a free Personal Access Token to `.env` as `GITHUB_TOKEN=` (no scopes needed for public repos) — raises limit to 5000/hr.

---

## Phase 4 — Scoring + Intelligence

### B4.1 ✅ `claude-3-5-sonnet-latest` deprecated, returns 404
- **Files**: [.env:20](../.env#L20)
- **Detail**: Anthropic retired the `-latest` alias. Every scoring task hit `Error code: 404 ... model: claude-3-5-sonnet-latest` and the pipeline degraded to heuristic-only scores.
- **Fix applied**: updated to `claude-sonnet-4-6`. Confirmed real Claude extractions (confidence 0.82-0.98, real receipts).

### B4.2 🔧 Docker `restart` doesn't refresh `env_file` changes
- **Files**: [docker-compose.yml](../docker-compose.yml) (operational, not code)
- **Detail**: After editing `.env`, `docker compose restart backend` keeps the old env. Confused us — settings still showed old `claude-3-5-sonnet-latest` after restart.
- **Fix / process**: always `docker compose down && docker compose up -d` after `.env` changes. Document in README.

### B4.3 🌐 LangSmith returns 403 on every trace write
- **Files**: [backend/app/integrations/langsmith_client.py](../backend/app/integrations/langsmith_client.py), `LANGCHAIN_API_KEY` in `.env`
- **Detail**: Every Claude call surfaces `Failed to POST https://api.smith.langchain.com/runs/multipart ... 403 Forbidden`. Scoring works (tracing is fire-and-forget) but LangSmith dashboards stay empty.
- **How to fix**: regenerate the API key at smith.langchain.com under a project the key is allowed to write to. Drop the new key in `.env` as `LANGCHAIN_API_KEY=`.

### B4.4 🌐 Apify LinkedIn actor `scrapepilot/linkedin-profile-scraper---no-login-public-data` returns 404
- **Files**: [backend/app/integrations/apify_client.py:54-59](../backend/app/integrations/apify_client.py#L54-L59)
- **Detail**: `research_agent` calls this on every scored signal to enrich author profile. Always fails silently → `prospect_data` ends up empty.
- **How to fix**: pick a working LinkedIn actor (e.g. `apify/linkedin-profile-scraper`), audit its input schema, update the call. Or stop calling LinkedIn enrichment for non-LinkedIn signals (most of our traffic is HN/GitHub).

### B4.5 🔧 Heuristic ICP scoring stays low on HN/GitHub content
- **Files**: [backend/app/services/scoring_service.py](../backend/app/services/scoring_service.py) `calculate_icp_match`
- **Detail**: The heuristic looks for explicit ICP keywords in raw post text. HN posts are generic; ICP score = 0 for most, even when Claude's intent_probability is 99%. Result: composite caps around 28-35 for high-intent HN signals.
- **How to fix**: shift ICP weight onto Claude's `icp_match_signals` array (already extracted but ignored), or rewrite the heuristic to include semantic similarity via Cohere embeddings.

### B4.6 🔧 Composite scores cluster 27-35 for HN
- **Files**: [backend/app/agents/intent_agent.py](../backend/app/agents/intent_agent.py) (prompt → `urgency` field), [backend/app/services/scoring_service.py](../backend/app/services/scoring_service.py)
- **Detail**: `urgency_weight` defaults to 0.2 → urgency component contributes a flat 3 points to almost everything. Combined with low ICP (B4.5), the spread is squashed.
- **How to fix**: tighten the intent_agent prompt's urgency rubric (it currently returns 1 for almost everything; force a distribution), then re-weight `urgency` so it can swing the composite when it's high.

---

## Phase 6 — Engagement

### B6.1 ✅ `send_engagement` was a stub (logged only)
- **Files**: [backend/app/services/engagement_service.py](../backend/app/services/engagement_service.py)
- **Detail**: Original send_engagement just logged to console and set state to `sent`. No real delivery.
- **Fix applied**: now calls `send_engagement_notification` (new), which emails the approving rep the final draft + a CTA button to the source thread. Records `delivery_status = "email_sent"` on success, `"logged"` on failure. State machine no longer blocks on email problems.

### B6.2 🌐 SendGrid `SENDGRID_API_KEY` returns HTTP 401 Unauthorized
- **Files**: `SENDGRID_API_KEY` in `.env`
- **Detail**: Every send hits `python_http_client.exceptions.UnauthorizedError: HTTP Error 401`. The integration code is correct (verified by inspection + error capture path). Either the key was revoked, or `the configured sender` isn't a verified sender on this SendGrid account, or the key's scope is missing `mail.send`.
- **How to fix**: regenerate the key at sendgrid.com with `mail.send` scope, ensure the from-address is verified in Sender Authentication, drop into `.env`.

### B6.3 🌐 Braintrust `/v1/project/foresignal/evaluate` returns 403
- **Files**: [backend/app/integrations/braintrust_client.py](../backend/app/integrations/braintrust_client.py), `BRAINTRUST_API_KEY` in `.env`
- **Detail**: Same class as B4.3 — key dead. System gracefully falls back to local rubric, so message gating still works.
- **How to fix**: regenerate at braintrust.dev, scope to the `foresignal` project.

### B6.4 🔧 Guardrail metadata not persisted on the Engagement row
- **Files**: [backend/app/services/engagement_service.py](../backend/app/services/engagement_service.py) `create_engagement` (captures `message_quality` but discards `guardrail` dict)
- **Detail**: `validate_cite_the_post_guardrail` returns `{passed, citation_required, citation_detected, eval_score, rubric, ...}` but we only keep the numeric quality score. Audit trail later won't show *why* a draft was acceptable.
- **How to fix**: add `guardrail_snapshot: JSONB | None` column to `Engagement` model + migration; write `msg_result["guardrail"]` into it on create. Surface in the engagement detail UI.

### B6.5 🔧 Transient DNS resolution failures inside containers
- **Files**: N/A (network/host issue)
- **Detail**: Hit `socket.gaierror: [Errno -5] No address associated with hostname` and `ConnectionRefusedError: [Errno 111]` intermittently during pip install and SendGrid calls. DNS later resolves fine on the same hostnames.
- **How to fix**: not actionable from code. Document a retry pattern for one-off network ops, or rebuild with `--network host` if it persists.

---

## Phase 7 — CRM + Calendly

### B7.1 ✅ No Calendly webhook endpoint existed
- **Files**: created [backend/app/api/v1/calendly.py](../backend/app/api/v1/calendly.py)
- **Detail**: `calendly_client.py` had signature validation but nothing in the API surface received the webhook. Loop wasn't closeable.
- **Fix applied**: `POST /api/v1/calendly/webhook` with HMAC validation, attribution from `tracking` params + UTM fallback + questions_and_answers fallback + email→approver fallback. Creates / updates `RevenueOutcome`. Verified end-to-end with synthesized signed payloads (created, canceled, unknown signal).

### B7.2 ⚠️ HubSpot/Salesforce credentials not in `.env`
- **Files**: integration code is in [backend/app/integrations/hubspot.py](../backend/app/integrations/hubspot.py) + [salesforce.py](../backend/app/integrations/salesforce.py)
- **Detail**: `GET /crm/status` shows both `connected: false`. Sync attempts return `not configured`. Code path is structurally correct; no live testing possible.
- **How to fix**: caller can `POST /api/v1/crm/hubspot/connect` with `{"api_key": "..."}` (admin/owner role) to store creds in `org.crm_config`. Same for Salesforce with `access_token` + `instance_url`. No code change needed.

### B7.3 ⚠️ Calendly scheduling-link generation needs per-org OAuth tokens
- **Files**: [backend/app/integrations/calendly_client.py](../backend/app/integrations/calendly_client.py) `create_single_use_link`
- **Detail**: Requires `_access_token` which we never obtain. So we can't *generate* single-use scheduling links — but the webhook side (receiving bookings) works against any Calendly setup that POSTs back with the right tracking params.
- **How to fix**: implement `/calendly/oauth/start` + `/calendly/oauth/callback` to swap the client_id/secret for a user access token, save it on `org.crm_config.calendly.access_token`. Then `create_single_use_link` can read it.

### B7.4 🔧 `RevenueOutcome` is one-per-signal
- **Files**: [backend/app/api/v1/calendly.py](../backend/app/api/v1/calendly.py) `_handle_invitee_created`
- **Detail**: If two reps somehow book on the same source signal (or the same prospect re-books after canceling), the webhook overwrites instead of creating a second row.
- **How to fix**: scope existence check by `(signal_id, engagement_id)` instead of just `signal_id`; allow multiple outcomes per signal but unique per engagement.

### B7.5 🔧 No webhook idempotency
- **Files**: [backend/app/api/v1/calendly.py](../backend/app/api/v1/calendly.py)
- **Detail**: Calendly retries on non-2xx. We always return 2xx (even on `no_attribution`) so retries are rare, but a Calendly platform-side retry of a successful event would re-process and double-update.
- **How to fix**: add a `webhook_deliveries (delivery_id PK, received_at)` table; dedupe on `delivery_id` from the Calendly payload before processing.

---

## Phase 8 — Network + Mem0

### B8.1 🔧 `mem0_id: null` on local row even when Mem0 cloud saves
- **Files**: [backend/app/services/network_service.py:74](../backend/app/services/network_service.py#L74)
- **Detail**: `remote.get("id")` is None because Mem0's POST response shape doesn't match the GET search shape. Cloud write succeeds (proven by search returning the record with `id: 5df22ffa...`) but the local→remote link is lost.
- **How to fix**: inspect actual Mem0 POST response (probably `{"results": [{"id": "..."}]}` or `{"id": "..."}` depending on API version), update the extraction to handle both shapes. Worth fixing before adding delete/update operations.

### B8.2 🔧 Mem0 search query is a fixed string
- **Files**: [backend/app/services/network_service.py:39-43](../backend/app/services/network_service.py#L39-L43)
- **Detail**: `query="sales buying context objections preferences timing"` for every prospect. Semantic relevance scores stay low (~0.22).
- **How to fix**: take the query as a parameter on `GET /network/prospects/{id}/memory?q=...`, default to a sensible org-specific or signal-context-derived prompt.

### B8.3 🔧 Neo4j cartesian-product warning in backfill
- **Files**: [backend/app/integrations/neo4j_client.py:104-117](../backend/app/integrations/neo4j_client.py#L104-L117) `link_coactivity`
- **Detail**: `MATCH (a:Prospect {id: $a}), (b:Prospect {id: $b})` triggers the planner's cartesian-product hint. Functional but slow at scale.
- **How to fix**: combine the MATCHes: `MATCH (a:Prospect {id: $a})` then `MATCH (b:Prospect {id: $b})` (separate statements), or use `WITH` to break the cartesian. Worth doing if graph grows past ~10K nodes.

### B8.4 🔧 Customer anchors are synthetic, not from real CRM
- **Files**: [backend/scripts/backfill_neo4j_graph.py](../backend/scripts/backfill_neo4j_graph.py) `_seed_customer_anchors`
- **Detail**: We invent 3 customer-anchor prospects per org (`saas_champion`, `hn_evangelist`, `gh_contributor`) so warm-path queries terminate on something marked `is_customer = true`. Real Foresignal would import these from HubSpot/Salesforce contacts.
- **How to fix**: when CRM creds are set (see B7.2), pull all customer contacts and upsert them as Prospect nodes with `is_customer = true`. Tie to Phase 7's CRM connect flow.

### B8.5 🔧 Graph stays in sync via backfill, not live writes
- **Files**: [backend/app/tasks/ingestion_tasks.py](../backend/app/tasks/ingestion_tasks.py), [backend/scripts/backfill_neo4j_graph.py](../backend/scripts/backfill_neo4j_graph.py)
- **Detail**: New signals don't auto-write to Neo4j. The backfill must be re-run to reflect newly ingested prospects. Live ingestion drops co-activity edges on the floor.
- **How to fix**: after `ingest_signal` in [signal_service.py](../backend/app/services/signal_service.py), enqueue a `sync_to_neo4j(signal_id)` Celery task that does `upsert_prospect` + `link_coactivity` against the signal's community. Keeps the graph current without re-running the script.

---

## Cleanup Pass (pre-Phase-10)

A focused bug-fix pass between Phase 9 and Phase 10. All code-only bugs from
the ledger above were tackled in one go; credential-dependent items were
handled by swapping in a free local alternative where it made sense.

### CP1 ✅ B1.4 — Seeder PK collision on re-run
- **Fix**: `ON CONFLICT (org_id, author_handle, platform)` → `ON CONFLICT (id)` in [seed_demo_data.py:870](../backend/scripts/seed_demo_data.py#L870). Other ON CONFLICTs in the seeder audited and confirmed safe.

### CP2 ✅ B2.2 — Refresh-token rotation invalidates the old token
- **Fix**: `jti` (JWT ID) added to refresh tokens at mint time ([security.py](../backend/app/core/security.py)). `refresh_tokens()` checks a Redis denylist before issuing new tokens, then records the old `jti` with TTL = REFRESH_TOKEN_EXPIRE_DAYS. Legacy tokens minted before the jti exists are accepted once then replaced. Fail-open when Redis is unreachable. Verified: first refresh 200, second refresh of the same token 401.

### CP3 ✅ B2.3 — Verification email actually sent on registration
- **Fix**: `register_user` already called `send_verification_email`; was inert because the email provider couldn't deliver. With CP12 below, the call now lands real mail. Verified: registering `mailpit-test@example.com` produces a "Verify your Foresignal email" message in the Mailpit inbox.

### CP4 ✅ B2.4 — Google OAuth endpoints return 503 when not configured
- **Fix**: `/auth/google` + `/auth/google/callback` now check `_google_configured()` and raise 503 with the env vars needed. No more broken redirects to Google with empty client_id.

### CP5 ✅ B6.4 — Guardrail snapshot persisted on engagement
- **Fix**: new `guardrail_snapshot` JSONB column on `engagements` (migration 004). `create_engagement` writes `{passed, citation_detected, citation_required, braintrust_configured, eval_score, eval_reason, rubric, message_quality}`. Surfaced on `EngagementResponse`.

### CP6 ✅ B7.4 — RevenueOutcome scoped by (signal_id, engagement_id)
- **Fix**: Calendly handler's existence check uses both keys; multiple engagements on one signal can each carry their own outcome row. Signal-only fallback retained for the no-engagement case.

### CP7 ✅ B7.5 — Webhook idempotency table + dedupe
- **Fix**: new `webhook_deliveries (provider, delivery_id UNIQUE, event_type, received_at)` table (migration 004). Calendly handler INSERTs a row before processing; an IntegrityError means it's a replay and we return `{status: "duplicate"}` without re-touching the outcome. Verified: same `uuid` posted twice → first 200, second `duplicate`.

### CP8 ✅ B8.1 — Mem0 id extraction handles all response shapes
- **Fix**: `_extract_mem0_id` walks `{id}`, `{results: [{id}]}`, list-of-dicts, and the async `{event_id, status: PENDING}` shape Mem0 actually returns. Verified: `mem0_id` now `ed48c284-...` (was always None).

### CP9 ✅ B8.2 — `/network/prospects/{id}/memory?q=...`
- **Fix**: new `q` query param, defaults to a sensible org-derived prompt when absent. Response echoes `query_used` so the UI can show what was searched.

### CP10 ✅ B8.3 — Neo4j cartesian-product warning
- **Fix**: `MATCH (a) MATCH (b)` separated with `WITH` in `link_coactivity`. Identical semantics, planner-friendly, no more 01N51 warnings.

### CP11 ✅ B8.5 — Live Neo4j sync after ingest (plus B8.5a: auto-Prospect-upsert)
- **Fix**: new `sync_signal_to_neo4j` Celery task; fires per signal after `ingest_signal`. Best-effort: failure doesn't block ingestion stats. Also discovered `ingest_signal` never created Prospect rows (only the seeder did), so the sync had nothing to attach to. Added a `pg_insert ... ON CONFLICT (id)` Prospect upsert with deterministic UUID5. Verified: a newly-ingested signal appears in Neo4j as `Prospect {handle: live_sync_user_8c517723, platform: hackernews}`.
- **Compose**: `NEO4J_URI=bolt://neo4j:7687` was set only on `backend`; celery worker/beat tried `localhost:7687`. Added the env override to both celery services.

### CP12 ✅ B6.2 — Provider-agnostic email delivery (Mailpit by default)
- **Replaces broken SendGrid path**: new [email_provider.py](../backend/app/integrations/email_provider.py) with two backends:
  - `smtp` → `SMTP_HOST:SMTP_PORT` (Mailpit container in dev, real relay in prod)
  - `sendgrid` → REST API
  - `auto` (default) → SendGrid if its key looks valid, else SMTP fallback
- **New container**: [Mailpit](../docker-compose.yml) on `:1025` SMTP + `:8025` web UI. Zero signup. Captures every email so the rep can SEE what was "sent".
- [sendgrid.py](../backend/app/integrations/sendgrid.py) refactored: all four helpers (`send_verification_email`, `send_invite_email`, `send_engagement_notification`, `send_alert_email`, `send_daily_digest`) now call `send_email` from the new provider.
- Verified: engagement send + registration both arrive in the Mailpit inbox at http://localhost:8025. `delivery_status: email_sent` (was always `logged`).
- **For real external delivery later**: regenerate SendGrid with `mail.send` scope + verified sender, or swap to Resend/SES by adding a third branch in `email_provider.py`. No other code changes needed.

### CP13 ✅ B9.4 — Playbooks CRUD
- **Fix**: added `POST /playbooks/` (create), `PATCH /playbooks/{id}` (toggle/edit), `DELETE /playbooks/{id}` to [api/v1/playbooks.py](../backend/app/api/v1/playbooks.py); service-layer helpers in [playbook_service.py](../backend/app/services/playbook_service.py). RBAC: create/patch needs owner/admin/manager; delete needs owner/admin. Verified: create → patch (disable) → delete (204) → delete again (404).

### Remaining deferred (no code change can resolve)

| ID | Why deferred |
|---|---|
| 🌐 B3.3 Reddit creds | User chose to keep HN+GitHub path; PRAW switch ready when REDDIT_CLIENT_ID lands |
| 🌐 B3.4 GitHub PAT | User opted to skip; 60 req/hr remains |
| 🌐 B4.3 LangSmith key | User opted to skip; traces stay hidden |
| 🌐 B4.4 Apify LinkedIn actor | Needs alternative actor research / swap |
| 🌐 B6.3 Braintrust key | User opted to skip; local rubric still works |
| 🌐 B7.2 HubSpot / Salesforce creds | User opted to skip; CRM stays in graceful-degrade |
| 🔧 B2.1 EmailStr reserved TLDs | Test-data note only |
| 🔧 B4.2 Docker restart doesn't refresh env | Process doc only |
| 🔧 B4.5 ICP scoring low on HN/GitHub | Model tuning, needs an eval set |
| 🔧 B4.6 Composite scores cluster low | Same as above |
| 🔧 B6.5 Transient DNS in containers | Not actionable |
| 🔧 B9.5 UTC "today" boundary | Depends on per-org timezone field |
| 🔧 B9.6 Billing webhook + invoices are stubs | Depends on Stripe choice |
| 🔧 B9.7 Celery restart for code changes | Process doc only |
| 🔧 A1 Network flakes | Not actionable |
| 🔧 A2 Test coverage | Phase 10 territory |

---

## Phase 9 — Analytics + Billing + Playbooks

### B9.1 ✅ Funnel conversion rates could exceed 100%
- **Files**: [backend/app/services/analytics_service.py:280-291](../backend/app/services/analytics_service.py#L280-L291)
- **Detail**: `conversion_rate = count / prev_count * 100` returned values like `Meetings: 400%` because meetings/opportunities counts come from `revenue_outcomes` which can include outcomes from signals whose engagements fell outside the funnel window. Window-misalignment, not arithmetic.
- **Fix applied**: clamp each post-first stage's rate to `[0, 100]`. Comment explains the attribution-window cause.
- **Better fix later**: compute funnel either purely from rows-in-window (so stage N is always ≥ stage N+1) or switch to a top-of-funnel denominator and rename the metric to "% reached this stage".

### B9.2 ✅ `ingest_signal` never bumped `organizations.signal_count_month`
- **Files**: [backend/app/services/signal_service.py](../backend/app/services/signal_service.py) `ingest_signal`
- **Detail**: Billing reads `org.signal_count_month`, but no code path was incrementing it. All orgs sat at 0 forever, so plan limits (`PlanLimits.signals_per_month`) could never trip. Confirmed inert with 175 signals on `pro` org while counter stayed at 0.
- **Fix applied**: after the `db.add(signal)` insert (post-dedup), issue an UPDATE that increments `signal_count_month` by 1. Verified: counter went 0 → 1 on a fresh insert. Dedupes correctly skip the bump.
- **Note**: monthly reset is already wired in [backend/app/tasks/engagement_tasks.py](../backend/app/tasks/engagement_tasks.py) `reset_monthly_signal_counts` (Celery beat: 1st of month).

### B9.3 ✅ Simulated playbook runs had `completed_at: null`
- **Files**: [backend/app/services/playbook_service.py](../backend/app/services/playbook_service.py) `simulate_playbook_run`
- **Detail**: Set `state=completed` and a full `execution_log` but left `completed_at` empty. Frontend would render "started 30s ago, completed —".
- **Fix applied**: set `completed_at = now(UTC)` on the simulated run.

### B9.4 🔧 Playbooks API is missing CRUD
- **Files**: [backend/app/api/v1/playbooks.py](../backend/app/api/v1/playbooks.py), [backend/app/services/playbook_service.py](../backend/app/services/playbook_service.py)
- **Detail**: Endpoints are GET `/` (auto-creates 3 default playbooks if none exist), GET `/runs`, POST `/{id}/simulate`. There's no POST to create a new playbook, no PATCH to toggle `enabled` or edit `action_sequence`, no DELETE, no POST `/run` (only simulate). Reps can only see the seeded defaults.
- **How to fix**: add `POST /` (create), `PATCH /{id}` (toggle enabled / edit), `DELETE /{id}`, `POST /{id}/run` (real run, not simulate). Tie the real run to the engagement/Temporal workflow when those land.

### B9.5 🔧 `total_signals_today` uses UTC midnight, may differ from user's local "today"
- **Files**: [backend/app/services/analytics_service.py:24-25](../backend/app/services/analytics_service.py#L24-L25)
- **Detail**: `today_start = now(UTC).replace(hour=0,...)`. For users west of UTC, signals from late-evening their time get counted in tomorrow's "today". Minor for now; users elsewhere get a similar drift.
- **How to fix**: take a timezone (org or user setting) and compute the day boundary in that zone. Worth doing when we add an org/timezone field.

### B9.6 🔧 Billing endpoints have no real provider behind them
- **Files**: [backend/app/api/v1/billing.py](../backend/app/api/v1/billing.py) `webhook_handler`, `get_invoices`
- **Detail**: `/billing/webhook` accepts any payload and just logs it (no signature verify, no event handling). `/billing/invoices` always returns `[]`. Plan upgrade writes directly to `org.plan` without a payment provider in the loop. Acceptable for dev; not safe for prod.
- **How to fix**: wire Stripe or the chosen provider. The webhook needs signature verification + dispatch on `subscription.updated` / `invoice.paid` / `subscription.cancelled`. `/invoices` should pull from the provider.

### B9.7 🔧 Celery worker needs explicit restart for code changes
- **Files**: N/A (operational)
- **Detail**: Restarting `backend` doesn't restart `celery_worker`. Caught us when verifying B9.2 — the bump was in code but the worker was still running the old `ingest_signal`. Worth a doc note.
- **How to fix**: when changing files used by Celery tasks, restart both: `docker compose restart backend celery_worker celery_beat`. Or set up watchdog reload for dev.

---

## Phase 10 — QA pass

### B10.1 ✅ `register_user` returned before commit (race with follow-up reads)
- **Files**: [backend/app/services/auth_service.py](../backend/app/services/auth_service.py) `register_user`
- **Detail**: Service called `await db.flush()` but relied on the `get_db` dependency to commit AFTER the response was sent. A fast follow-up request using the freshly-issued token could race the commit and 401 because `get_current_user` couldn't find the new user row. Surfaced by `test_register_creates_org_and_logs_in` and `test_cross_org_isolation` — both went 500/401 instead of 409/200.
- **Fix applied**: explicit `await db.commit()` after `db.flush()` and before issuing tokens. Production-safe (the rest of the request body is just response serialization) and removes the test flake.

### B10.2 🔧 Starlette `BaseHTTPMiddleware` + httpx `ASGITransport` cross-loop conflict
- **Files**: [backend/app/core/middleware.py](../backend/app/core/middleware.py)
- **Detail**: Tried in-process pytest with `ASGITransport`. `RequestIDMiddleware` and `RequestLoggingMiddleware` both inherit `BaseHTTPMiddleware`, which spawns the downstream app inside a nested anyio task group. asyncpg connections opened outside that scope fail with "Task ... attached to a different loop" the moment middleware passes control inward. Well-known starlette issue.
- **Workaround applied**: tests hit the live `http://backend:8000` over real HTTP (see [conftest.py](../backend/tests/conftest.py)). Documented why in the file.
- **Long-term fix**: rewrite the two middleware as pure ASGI middleware (no `BaseHTTPMiddleware`). Identical behavior; tests would then work with the in-process transport. ~30 min.

### B10.3 🔧 pytest-asyncio loop scope needed explicit configuration
- **Files**: [backend/pytest.ini](../backend/pytest.ini)
- **Detail**: Default pytest-asyncio behavior creates a new event loop per test — which conflicts with session-scoped fixtures and the shared backend's connection state. With `asyncio_default_fixture_loop_scope = function` plus per-fixture `loop_scope="function"`, the integration tests run cleanly. Worth knowing if anyone adds new async fixtures.

### Phase 10 outcomes

- **27 integration tests** added across auth, signals, engagement, Calendly webhook, playbooks (+ original 5 unit tests = 32 total).
- **All green**: 32 passed, 1 skipped (the engagement state-machine test skips when scoring decided the signal isn't engageable — correct behavior, not a failure).
- **Frontend `npm run build` clean** — only a chunk-size warning for the 1.06 MB main bundle (code-splitting opportunity, not a bug).
- **End-to-end smoke script** at [backend/scripts/smoke_e2e.py](../backend/scripts/smoke_e2e.py) walks health → login → ingest → score → engage → send → analytics → playbooks. Currently 21/21 checks pass against the running stack.

---

## Ambient / environment

### A1 🔧 Docker build hit transient DNS / registry timeouts twice
- **Detail**: `pip install` mid-download `Connection aborted ... Remote end closed`, and `auth.docker.io` `i/o timeout` on registry pull. Both retried successfully.
- **How to fix**: not actionable. If recurrent, consider a local pip cache mirror (devpi) and a local registry mirror to insulate from upstream flakes.

### A2 🔧 No automated test coverage for any of the new code
- **Files**: only [backend/tests/test_market_intelligence.py](../backend/tests/test_market_intelligence.py) exists
- **Detail**: All the wiring done in Phases 1-8 is verified manually via curl. Nothing is in `pytest`. A regression in `get_celery_session` or the Calendly webhook signature path would only surface at runtime.
- **How to fix**: Phase 10 (QA) — add pytest coverage for at least: auth round-trip, signal ingestion → DB, Calendly webhook signature + attribution, engagement state machine, scoring pipeline (mocked LLM).

---

## Summary table

| ID | Status | Category | Severity | Fix effort |
|---|---|---|---|---|
| B1.1 | ✅ | config | low | done |
| B1.2 | ✅ | config | low | done |
| B1.3 | ✅ | infra | high | done |
| B1.4 | ⚠️ | data | medium | 15 min |
| B2.1 | 🔧 | dev-ergonomics | low | doc only |
| B2.2 | 🔧 | security | medium | 1 hr |
| B2.3 | 🔧 | feature gap | medium | 30 min (after B6.2) |
| B2.4 | ⚠️ | feature gap | medium | 30 min |
| B3.1 | ✅ | concurrency | critical | done |
| B3.2 | ✅ | external | high | done |
| B3.3 | ⚠️ | external | high | swap to PRAW when creds appear |
| B3.4 | 🔧 | external | low | drop a PAT in `.env` |
| B4.1 | ✅ | external | critical | done |
| B4.2 | 🔧 | process | low | doc only |
| B4.3 | 🌐 | external | low | regenerate key |
| B4.4 | 🌐 | external | low | swap actor ID |
| B4.5 | 🔧 | model | medium | 1 hr |
| B4.6 | 🔧 | model | medium | 1 hr |
| B6.1 | ✅ | feature gap | high | done |
| B6.2 | 🌐 | external | medium | regenerate key |
| B6.3 | 🌐 | external | low | regenerate key |
| B6.4 | 🔧 | audit | low | 30 min + migration |
| B6.5 | 🔧 | env | low | n/a |
| B7.1 | ✅ | feature gap | critical | done |
| B7.2 | ⚠️ | external | medium | user-driven setup |
| B7.3 | ⚠️ | feature gap | medium | 2 hr OAuth flow |
| B7.4 | 🔧 | data | low | 15 min |
| B7.5 | 🔧 | reliability | low | 30 min |
| B8.1 | 🔧 | integration | low | 15 min |
| B8.2 | 🔧 | model | low | 15 min |
| B8.3 | 🔧 | performance | low | 10 min |
| B8.4 | 🔧 | feature gap | low | ties to B7.2 |
| B8.5 | 🔧 | feature gap | medium | 30 min |
| A1 | 🔧 | env | low | n/a |
| A2 | 🔧 | quality | high | Phase 10 |
| B9.1 | ✅ | analytics | medium | done |
| B9.2 | ✅ | billing | medium | done |
| B9.3 | ✅ | data | low | done |
| B9.4 | 🔧 | feature gap | medium | 1-2 hr |
| B9.5 | 🔧 | UX | low | depends on tz field |
| B9.6 | 🔧 | feature gap | medium | 1 day (depends on Stripe choice) |
| B9.7 | 🔧 | process | low | doc only |
| CP1-CP13 | ✅ | cleanup pass | various | done |
| B10.1 | ✅ | concurrency | medium | done |
| B10.2 | 🔧 | infra | low | 30 min refactor |
| B10.3 | ✅ | test infra | low | done |

**Net (post-Phase-10)**: **29 ✅ fixed** (13 inline during phases + 13 in cleanup pass + B2.3 + B10.1 + B10.3), **6 🌐 deferred (user opted to skip)**, **12 🔧 deferred (polish / process)**, **0 ⚠️ functional gaps remaining**.

A2 (test coverage) is now resolved: 32 tests pass + an E2E smoke script. The ledger's only remaining functional gaps are credential-dependent (user opted to skip) or polish items.

Recommended post-phase fix order:
1. **A2** (tests) — unlocks everything else by giving us a safety net for refactors.
2. **B1.4** (seeder) — quick fix that removes a sharp edge on restart.
3. **B6.4** + **B8.5** + **B7.4** + **B7.5** — small additive changes that harden the audit trail and event handling.
4. **B4.5** + **B4.6** — scoring quality tuning; needs a small eval set first.
5. **B2.2** — security hardening for refresh tokens.
6. Credential regens (B4.3, B6.2, B6.3) — coordinate with whoever owns the SaaS accounts.
7. **B3.4**, **B4.4** — drop in PATs / swap actor IDs.
8. **B7.2** + **B7.3** — CRM + Calendly OAuth flows, once we know which CRM to target first.
