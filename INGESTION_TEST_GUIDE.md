# Ingestion Test & Debug Guide — HackerNews + Reddit (Client B)

A click-by-click walkthrough to log in as **Client B**, trigger ingestion, and prove
that **HackerNews** and **Reddit** are pulling signals correctly. Each step lists the
**expected behaviour** so you can spot and note anything that deviates while debugging.

> Scope: this is a focused ingestion smoke test. For the full app lifecycle see
> `TESTING_MANUAL.md`.

---

## 0. Prerequisites

| What | Where | Notes |
|---|---|---|
| Frontend app | http://localhost:3000 | The UI you click through |
| Backend API | http://localhost:8000 | Receives `POST /signals/ingest` |
| API docs (optional) | http://localhost:8000/docs | Gated by `ENABLE_API_DOCS` |
| Celery worker + beat | terminal / `docker compose logs -f worker` | **This is where ingestion actually runs.** Keep it visible. |

Before starting, confirm the stack is up:

```powershell
docker compose ps
# expect: api, worker, beat, postgres, redis all "Up"
```

Keep the **worker logs streaming in a second window** — ingestion is an async Celery
task, so the UI only says "dispatched"; the real story (how many HN/Reddit items were
fetched) is printed by the worker.

```powershell
docker compose logs -f worker
```

---

## 1. Log in as Client B (Vertex Robotics)

| Step | Action | Field / value | Expected behaviour |
|---|---|---|---|
| 1 | Open the app | http://localhost:3000 | Redirected to **/login**. You see "Welcome back", a Google button, and the email/password form. |
| 2 | If a session is already active | Top-bar user menu → **Sign out** | Returns to /login. |
| 3 | Enter Client B credentials | Email `owner.vertex@example.com` · Password `Test1234!` | — |
| 4 | Click **Sign in** | — | Land on the **Dashboard** (`/`). Sidebar shows all sections. Top bar shows **Vertex Robotics**. No `[demoFallback]` warnings in the browser console (means you're on real data, not demo mode). |

> If Client B doesn't exist yet, create it: /signup → Full name `Vic Owner`,
> email `owner.vertex@example.com`, password `Test1234!`, company `Vertex Robotics`,
> tick both checkboxes → **Create account**. You'll land on an empty workspace.

**Debug note to record:** If you instead see demo data (e.g. Acme signals) or
`[demoFallback]` in console, the frontend couldn't reach the backend — the app silently
falls back to canned demo data. Fix the API connection before trusting any result below.

---

## 2. (One-time) Set Client B's ICP so HackerNews has keywords

HackerNews ingestion **needs keywords**. There are two ways to supply them, and a quirk
to know about (see §3). The clean way is to configure the org ICP once:

| Step | Action | Value | Expected behaviour |
|---|---|---|---|
| 1 | Sidebar → **Settings** | — | ICP / scoring configuration form loads. |
| 2 | Fill **Keywords** | `robotics, automation, ROS, motion control` | Comma-separated chips/text accepted. |
| 3 | Fill **HN keywords** (if a separate field exists) | `robotics, automation` | Used to filter Ask/Show/new + top stories. |
| 4 | (Optional) **Subreddits** | `robotics, automation, ROS` | Needed for the Reddit source. |
| 5 | (Optional) **GitHub repos** | `ros/ros` | `owner/repo` format. |
| 6 | Click **Save All Settings** | — | Toast **"Settings saved successfully"**. |

Once ICP keywords are saved, you can trigger HackerNews ingestion with the keyword
fields left blank and it will use these defaults.

---

## 3. Trigger ingestion (HackerNews + Reddit)

| Step | Action | Field / value | Expected behaviour |
|---|---|---|---|
| 1 | Sidebar → **Signals** | — | Signals feed page. If empty: "Adjust your filters or trigger a new ingestion". |
| 2 | Click **Trigger Ingestion** (top-right button, lightning icon) | — | A modal **"Trigger Ingestion"** opens. |
| 3 | Source toggles | Turn **HackerNews ON**, **Reddit ON**, GitHub optional | Active sources are highlighted green. (Default is HackerNews + GitHub on, Reddit off.) |
| 4 | **Subreddits** (field appears when Reddit is on) | `robotics, automation, ROS` | Comma-separated. **Required for Reddit.** |
| 5 | **Reddit keywords** (field appears when Reddit is on) | `looking for, need a robot, automation tool` | Comma-separated. **Required for Reddit.** |
| 6 | **GitHub repos** (if GitHub on) | `ros/ros` or leave blank for ICP default | — |
| 7 | **Limit per source** | `20` | 1–500. |
| 8 | Click **Start Ingestion** | — | Button shows spinner "Dispatching...", then a toast **"Ingestion task dispatched. Signals will appear shortly."** and the modal closes. |

### ⚠️ Critical quirk to know while testing

- The **keyword input box only appears when the Reddit toggle is ON.** The keywords you
  type there are sent to the backend, which then uses **those same keywords for
  HackerNews too** (a typed `keywords` value overrides the stored `hn_keywords`).
- So if you want HackerNews to filter on **specific** keywords in this run, you must
  enable Reddit to expose the keyword field (or pre-set ICP keywords per §2). With
  HackerNews-only and blank fields, HN falls back to the org's **ICP keywords** — if
  those are empty, **HackerNews fetches nothing** (see the warning in §5).
- Reddit will **not** run unless **both** a subreddit and a keyword are provided.

---

## 4. Watch it run in the worker logs (the real verification)

Switch to the `docker compose logs -f worker` window. Within a few seconds you should
see lines like:

```
Starting signal ingestion for org <client-b-uuid>
Fetched N signals from HackerNews for org <client-b-uuid>
Fetched M signals from Reddit for org <client-b-uuid>
Ingested K signals for org <client-b-uuid>
```

| Log line | Means | What to note |
|---|---|---|
| `Fetched N signals from HackerNews` with **N > 0** | HN client hit the Firebase API, matched your keywords | ✅ HackerNews ingesting properly |
| `Fetched M signals from Reddit` with **M > 0** | Reddit pulled via public JSON (or PullPush fallback) | ✅ Reddit ingesting properly |
| `No signals fetched for org ... (sources=[...])` | Nothing matched / source skipped | ❌ See §6 |
| `Fetched 0 signals from HackerNews` | API reached but **no keyword matches** | Broaden keywords (e.g. `AI`, `startup`) to confirm the pipe works, then narrow |
| `Failed to ingest signal: <url>` | One item failed to persist (others continue) | Note the URL; usually a schema/dedupe edge case |
| `Signal ingestion failed ... self.retry` | Task errored; Celery retries up to 3× | Read the traceback above it |

**Source mechanics (so you know what "working" looks like):**
- **HackerNews** — public Firebase REST API (`hacker-news.firebaseio.com`), free, no
  auth. Pulls `top`, `ask`, `new` feeds, keyword-filters titles/text, expands top
  comments. No credentials needed — if it returns 0, it's keywords or connectivity.
- **Reddit** — `PublicRedditClient`: tries Reddit's unauth JSON first, falls back to
  **PullPush** (free, keyless) when Reddit 403-blocks the server. No Reddit account/app
  required for *ingestion*. (Reddit API creds are only used later for posting replies.)

---

## 5. Verify in the UI

| Step | Action | Expected behaviour |
|---|---|---|
| 1 | Back on **Signals**, wait ~5–15s and refresh | New signal cards appear. (Server data has a 5-min stale time; a manual refresh forces a refetch.) |
| 2 | Look at the **stats cards** at the top | Platform breakdown shows e.g. `HN 12 · reddit 5`. Confirms both sources landed. |
| 3 | **Filter by platform** → HackerNews | Only HN cards show; each links to `news.ycombinator.com/item?id=...`. |
| 4 | **Filter by platform** → Reddit | Only Reddit cards show; each links to a reddit.com permalink. |
| 5 | Open one card → **Signal detail** | Shows content, author handle, score badge (after scoring runs), and intelligence receipts (exact quote). |
| 6 | Cross-check counts | UI platform counts should match the `Fetched N / Fetched M` numbers from the worker log. |

**Multi-tenant sanity (optional):** Log out, log in as **Client A**
(`owner.northwind@example.com` / `Test1234!`). Client A's Signals should show **only**
its own topics — **none** of Client B's robotics signals. If Client B's data leaks into
Client A, that's a tenant-isolation bug worth recording.

---

## 6. Debugging matrix — behaviour → likely cause

Record the observed symptom, the matching cause, and your fix attempt.

| Symptom | Likely cause | Where to confirm / fix |
|---|---|---|
| Toast "dispatched" but **no log lines** in worker | Worker not running / not consuming the queue | `docker compose ps` (worker Up?), check Redis broker connectivity |
| `No signals fetched ... sources=['hackernews']` | HN keywords empty (blank fields **and** empty ICP) | Set ICP keywords (§2) or enable Reddit to expose the keyword field (§3) |
| HackerNews `Fetched 0` but Reddit works | Keywords too narrow, or HN feeds quiet right now | Temporarily use a broad keyword like `AI` to prove the path |
| Reddit source **skipped entirely** (no Reddit log line) | Missing subreddit *or* keyword (both required) | Re-open modal, fill both fields |
| Reddit `Fetched 0` but log shows it ran | Reddit 403'd and PullPush also had no matches | Try common subreddits (`SaaS`, `startups`) + loose keywords |
| Signals appear in worker log but **not in UI** | Frontend on stale cache or demo fallback | Hard refresh; check console for `[demoFallback]` (API unreachable) |
| 403 / "Forbidden" toast on Start Ingestion | Logged-in user isn't **owner/admin** | `/signals/ingest` requires owner or admin role; log in as the owner |
| UI shows demo/Acme signals for Client B | Backend unreachable → silent demo fallback | Fix API URL / CORS; verify `GET /auth/me` succeeds |
| `Failed to ingest signal: <url>` for some items | Duplicate URL (dedupe) or schema mismatch | Expected for dupes; investigate if **all** fail |
| Signals never get a **score** | Scoring task/LLM key issue, not ingestion | Separate pipeline — check `ANTHROPIC_API_KEY` and scoring worker |

---

## 7. Quick API-only path (bypass the UI)

Useful to isolate whether a problem is frontend or backend. Get a token by logging in,
then:

```powershell
# Trigger ingestion directly (token from localStorage or /auth/login)
$token = "<access_token>"
$body = @{
  sources      = @("hackernews","reddit")
  subreddits   = @("robotics","automation")
  keywords     = @("automation","robot","looking for")
  limit        = 20
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://localhost:8000/api/v1/signals/ingest" `
  -Headers @{ Authorization = "Bearer $token" } `
  -ContentType "application/json" -Body $body
# -> 202 { "detail": "Ingestion task dispatched", ... }

# Then list signals to confirm
Invoke-RestMethod -Uri "http://localhost:8000/api/v1/signals/?page_size=50" `
  -Headers @{ Authorization = "Bearer $token" }
```

If the API path produces signals but the UI doesn't, the bug is in the frontend
(caching / demo fallback). If neither works, it's the worker or the source clients.

---

## 8. What to write down for each run

For every ingestion test, capture:

1. **Who** — which client/org (Client B), which role.
2. **Inputs** — sources toggled, subreddits, keywords, limit.
3. **Worker log** — the exact `Fetched N from HackerNews` / `Fetched M from Reddit` /
   `Ingested K` lines (copy/paste).
4. **UI result** — platform counts on the stats cards; did they match the log?
5. **Deviation** — any toast error, console warning, 0-count, or leakage, mapped to the
   §6 matrix.
6. **Timing** — seconds from "Start Ingestion" to signals visible.

This gives a reproducible record to compare healthy vs broken runs.
