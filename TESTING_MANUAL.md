# Foresignal — Manual Testing Manual

> A step-by-step guide for manually testing every feature of Foresignal, with the
> exact dummy data to enter and the response you should expect at each step.
> Written for a tester who has **never used the app before**.
>
> Testing style: **multi-client / multi-tenant** — you will create several separate
> "client" workspaces and prove that their data stays isolated, then exercise the
> in-org team roles.

---

## 0. What is Foresignal? (read this first — 60 seconds)

Foresignal is an **AI Community Intent Revenue Engine**. In plain words:

1. It **watches public community conversations** (Reddit, HackerNews, GitHub, LinkedIn)
   for people who sound like they want to buy a product like yours.
2. An **AI pipeline scores each "signal"** for how strong the buying intent is, and
   explains *why* with exact quotes ("receipts").
3. It **drafts an outreach message** for the high-intent ones and puts them in an
   **approval queue** where a human approves/edits before anything is sent.
4. After outreach it **tracks the outcome** (meeting booked, deal won/lost) and
   **attributes revenue** back to the original conversation.

Each **client = one "organization" (workspace)**. Everything you see is scoped to the
org you are logged into. That is the basis of the multi-client testing below.

---

## 1. Before you start

### 1.1 Start the application (full stack)

From the project root:

```bash
docker compose up --build
```

Wait until the logs settle. The backend container automatically:
1. waits for PostgreSQL,
2. runs database migrations (`alembic upgrade head`),
3. seeds demo data (because `SEED_DEMO_DATA=true`),
4. starts the API.

### 1.2 The URLs you will use

| What | URL | Notes |
|---|---|---|
| **App (frontend)** | http://localhost:3000 | Where you do all UI testing |
| Backend API | http://localhost:8000 | Raw API |
| Swagger (API docs) | http://localhost:8000/docs | Optional API testing (Appendix A) |
| **Mailpit (fake inbox)** | http://localhost:8025 | Where signup verification emails land |
| Health check | http://localhost:8000/health | Should return status OK |

### 1.3 Confirm the backend is healthy

Open http://localhost:8000/health in a browser. **Expected:** a JSON response with
database and Redis reported as healthy/ok. If this page errors, the backend is not up —
do not start testing yet (the UI would only show mock data; see §2).

### 1.4 Tools to keep open while testing

- The app at http://localhost:3000
- **Browser DevTools Console (press F12 → "Console" tab)** — this is mandatory, see §2.
- Mailpit at http://localhost:8025 (for signup email steps)

---

## 2. ⚠️ CRITICAL: how to tell REAL data from MOCK data

Foresignal's frontend has a **safety net**: if any screen's backend call fails (returns
an error code `404/405/500/502/503/504`, or no response at all), the screen **silently
falls back to built-in mock "demo" data** instead of showing an error.

When this happens, it prints a warning to the browser console that looks like:

```
[demoFallback] Backend /signals/ returned 500; using mock data. Check the API before trusting this view.
```

**Why this matters for your testing:**

- The mock data is the **same fake "Acme" data for every client**. So if a screen is
  showing mock data, it is **NOT proving anything about a real client** and **NOT
  proving data isolation**.
- A screen that loads with **no `[demoFallback]` warning** = real backend data for the
  logged-in client. ✅ Trust it.
- A screen that logs a `[demoFallback]` warning = mock data. ⚠️ Note it as a finding;
  do not treat it as that client's real data.

> **Rule of thumb:** keep the Console open. After every page load, glance at it. If you
> see `[demoFallback]`, write down which page and which URL/status in your results log.

**Known mock-backed surface today:** the **Team** page (§9). It calls `/org/*`
endpoints that don't exist yet, so it always falls back to local mock data stored in
your browser. Treat all Team results as "demo only."

---

## 3. Test accounts & dummy data

### 3.1 Accounts you will use

| Role in testing | Company name | Email | Password | Plan | Purpose |
|---|---|---|---|---|---|
| **Demo** (pre-seeded) | Acme SaaS Inc. | `demo@foresignal.io` | `demo1234` | **Pro** | Rich, fully-populated workspace — explore all features |
| **Client A** (you create) | Northwind Analytics | `owner.northwind@example.com` | `Test1234!` | Starter | A fresh workspace — run the full new-client lifecycle |
| **Client B** (you create) | Vertex Robotics | `owner.vertex@example.com` | `Test1234!` | Starter | A second workspace — used to prove isolation vs Client A |

> The Demo account and its data are created automatically by the seeder. Client A and
> Client B you create yourself in §5.

### 3.2 Per-client ICP / ingestion dummy values

Use **different** values per client so cross-leakage is obvious if it ever happens.

| Field | Client A — Northwind Analytics | Client B — Vertex Robotics |
|---|---|---|
| Industries | `Data Analytics`, `B2B SaaS` | `Robotics`, `Manufacturing` |
| Company stage | `Series A` | `Series B` |
| ACV range | `5000` – `40000` | `25000` – `150000` |
| Target geos | `North America` | `Europe` |
| Persona keywords | `Head of Data`, `Analytics Lead` | `VP Operations`, `Plant Manager` |
| Subreddits | `dataengineering`, `analytics` | `robotics`, `manufacturing` |
| Monitoring keywords | `looking for a data platform`, `BI tool recommendation` | `factory automation`, `cobot vendor` |
| Ingestion (HackerNews) keywords | `data platform`, `analytics` | `robotics`, `automation` |
| Ingestion (GitHub) repos | `apache/superset` | `ros/ros` |

### 3.3 Team invite dummy data (used in §9)

| Email | Role |
|---|---|
| `ana.manager@example.com` | manager |
| `sam.sdr@example.com` | sdr |
| `val.viewer@example.com` | viewer |

### 3.4 Engagement outcome dummy data (used in §6.3 / §7)

| Field | Value |
|---|---|
| Meeting scheduled | On |
| Meeting date | any future date/time |
| Opportunity value | `36000` |
| Deal status | `won` |

---

## 4. How to read the test steps

Every test is a small table:

| # | Action | Dummy input | Expected response |
|---|---|---|---|

- **Action** = what you click/do.
- **Dummy input** = what to type (or "—" if none).
- **Expected response** = what should happen if it works. If it does something else,
  it's a **Fail** — record it in the results log (§12).

Toast = the little notification that pops up (bottom/top corner).

---

## 5. PART 1 — Authentication & multi-client setup

### 5.1 Log in to the seeded Demo workspace

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open the app | http://localhost:3000 | Redirected to **/login**. Page shows "Welcome back", a Google button, email/password form, and a **"Demo Workspace"** box showing `demo@foresignal.io / demo1234`. |
| 2 | Enter credentials and click **Sign in** | `demo@foresignal.io` / `demo1234` | You are logged in and land on the **Dashboard** (`/`). Sidebar with all sections appears. No `[demoFallback]` warnings in console (real data). |
| 3 | Look at the Dashboard | — | KPI cards show **non-zero** numbers (signals, pending approvals, reply rate, pipeline). This confirms the seeded Pro org has rich data. |

### 5.2 Validation checks on the login form (negative tests)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Log out first (top-bar user menu → Sign out), then try a wrong password | `demo@foresignal.io` / `wrongpass` | Login fails with an error like **"Invalid email or password"**. You stay on /login. |
| 2 | Try an unknown email | `nobody@example.com` / `whatever1` | Same **"Invalid email or password"** error (the app does not reveal whether the email exists). |

### 5.3 Register Client A (Northwind Analytics)

Go to **/signup** (the "Sign up" link at the bottom of the login page).

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Notice the submit button | — | **"Create account" is disabled** until both checkboxes are ticked. |
| 2 | Try a too-short password, then blur the field | Password: `abc` | Inline error **"Password must be at least 8 characters"**. |
| 3 | Try an invalid email | Email: `not-an-email` | Inline error **"Please enter a valid work email"**. |
| 4 | Fill the form correctly | Full name `Nora Owner`, Work email `owner.northwind@example.com`, Password `Test1234!`, Company `Northwind Analytics` | No validation errors. Button still disabled (checkboxes not ticked). |
| 5 | Tick **only** Terms, leave Privacy unticked | — | Button stays **disabled**. |
| 6 | Tick **both** Terms and Privacy | — | Button becomes **enabled**. |
| 7 | Click **Create account** | — | Account is created, you are auto-logged-in, and land on the **Dashboard** for the new **Northwind Analytics** workspace. |
| 8 | Look at the Dashboard now | — | KPI numbers are **0 / empty** (this is a brand-new org with no signals yet). Empty-state messages may appear. ⚠️ Watch the console: some read-only widgets may show a `[demoFallback]` warning — note any that do. |

### 5.4 Confirm the verification email (Mailpit)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Mailpit | http://localhost:8025 | The inbox lists a verification email addressed to `owner.northwind@example.com`. |
| 2 | Open the email | — | It contains a verification link/token. (Clicking is optional — the app works unverified; this just confirms email sending works.) |

### 5.5 Duplicate-email guard (negative test)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Log out, go to /signup, and try to register again with Client A's email | Email `owner.northwind@example.com`, any other fields, both boxes ticked | Registration **fails** with a "user with this email already exists" style error (HTTP 409). No second account is created. |

### 5.6 Register Client B (Vertex Robotics)

Repeat §5.3 with Client B's data:

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Sign up | Full name `Vic Owner`, email `owner.vertex@example.com`, password `Test1234!`, company `Vertex Robotics`, both boxes ticked | New **Vertex Robotics** workspace created, logged in, empty Dashboard. |

You now have **three** independent workspaces: Acme (Demo/Pro), Northwind (A/Starter),
Vertex (B/Starter).

### 5.7 Switching accounts during testing

To switch clients: top-bar user menu → **Sign out**, then log in as the other account.
(Each login replaces the stored session.)

---

## 6. PART 2 — Full feature walkthrough (run as the **Demo** Pro org)

Log in as `demo@foresignal.io / demo1234`. The Demo org has rich seeded data, so this is
the best place to see every feature populated. Visit each sidebar item in turn.

### 6.1 Dashboard (`/`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Dashboard | — | Four KPI cards: **Signals Today, Pending Approvals, Reply Rate, Pipeline Influenced** with non-zero values. |
| 2 | Look at the three intelligence cards | — | **Pre-Visit Intent**, **Counter-Signals**, **Hijack Openings** with counts. |
| 3 | Look at the charts | — | A **Signal-to-Revenue Funnel**, a **Signal Volume** line chart, and a **Platform Breakdown** donut (Reddit/LinkedIn slices). |
| 4 | Console check | — | No `[demoFallback]` warnings (data is real seeded data). |

### 6.2 Signals (`/signals`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Signals | — | Stats tiles at top (total / by status / high-score), and a feed of signal cards each with a **score badge**, platform, author, snippet. |
| 2 | Filter by platform | choose **Reddit** | List narrows to Reddit signals only. |
| 3 | Filter by status | choose **scored** | List shows only scored signals. |
| 4 | Use the score range / search filter | search text e.g. `CRM` | List narrows to matching signals. |
| 5 | Click a signal card | — | A **detail view** opens showing the full content, **score breakdown** (ICP / authority / intent / urgency / revenue), intent class, pain point, and **receipts** (exact quotes). |
| 6 | Ignore a signal | click **Ignore** on a card | The signal moves to status **ignored** and drops out of the active list. |
| 7 | Open the **Trigger Ingestion** modal | click **+ / Trigger Ingestion** | Modal with source toggles **HackerNews / GitHub / Reddit**, optional fields, and a **limit** (default 20). |
| 8 | Negative: deselect all sources, Submit | — | Toast error **"Pick at least one source"**. |
| 9 | Negative: enable **Reddit** but leave subreddit/keyword empty, Submit | — | Toast error **"Reddit source needs at least one subreddit + keyword"**. |
| 10 | Valid: enable **HackerNews + GitHub**, keywords `data platform`, limit 10, Submit | — | Modal closes; ingestion starts. New signals appear in the feed within a short time (status **new**, then **scored** once the AI pipeline runs — see §7 for the detailed live flow). |

> Note: HackerNews/GitHub ingestion needs no paid key. Reddit ingestion needs an Apify
> token; without it, Reddit ingestion may return nothing or fall back to a sample.

### 6.3 Engagement (`/engagement`)

This is the human-in-the-loop approval queue.

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Engagement | — | Stat tiles: **Pending Approval, Sent Today, Reply Rate, Total**. Tabs: **Pending Approval / Sent / All**. |
| 2 | On the **Pending** tab, inspect an approval card | — | Two columns: left = **Original Signal**, right = **AI-Generated Message** (editable). A **score badge**, platform/action badges, and a **Guardrail** panel (Passed/Blocked, citation yes/no) may show. |
| 3 | Edit a draft | click **Edit**, change the text | Textarea becomes editable; button changes to **"Edit & Approve"**. |
| 4 | Approve with edit | click **Edit & Approve** | Card shows "Approving…/Saving…", then the engagement leaves the Pending queue (moves to **approved**). Pending count drops by 1. |
| 5 | Approve via keyboard | focus the page (not a text box), press **A** | The **first** pending card is approved. (Shortcuts: **A**=approve, **R**=reject, **E**=edit.) |
| 6 | Reject one | click **Reject** (or press **R**) | Card shows "Rejecting…", engagement moves to **rejected** and leaves the queue. |
| 7 | Go to the **Sent** tab | — | Table of approved/sent engagements. An **approved** row shows a **Send** button. |
| 8 | Send an approved engagement | click **Send** | Row state moves to **sent**, **Delivery** shows "delivered". |
| 9 | Mark a reply | on a **sent** row click **Mark reply received** | Reply column updates to show a reply time. |
| 10 | Record an outcome | click **Record Outcome** on a sent row, then fill the modal | Modal opens (see dummy data §3.4). |
| 11 | Fill & submit the outcome | Meeting **On**, future date, value `36000`, status **won**, click **Record Outcome** | Modal closes; the outcome is saved (this feeds Analytics/revenue). |

### 6.4 Intelligence (`/intelligence`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Intelligence | — | Four stats: **Signals analyzed, Pre-visit prospects, Counter-signals, Hijack openings**. |
| 2 | Read the **Pre-Visit Feed** | — | Cards showing each signal's buying stage, optional **counter-signal**/**hijack** tags, the content, and a **Receipt: "…"** quote with a **Source** link. |
| 3 | Right column | — | **Buying Stage Mix** bars, **Competitor Mentions** chips, and (if present) a **Platform Heatmap** (hot/warm/cool). |

### 6.5 Playbooks (`/playbooks`)

The Demo org has 3 seeded playbooks (Competitor Hijack, Counter-Signal Suppression,
Pre-Visit Hot Account).

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Playbooks | — | Cards for the seeded playbooks, each showing a **Live/Paused** badge, trigger type, action steps, run count, and buttons **Simulate / Pause / Edit / Runs / Delete**. |
| 2 | Simulate one | click **Simulate** | The playbook runs a simulation (button shows pending; a run is recorded). |
| 3 | View runs | click **Runs** | A drawer slides in listing recent runs with state, step count, and a JSON execution log. |
| 4 | Toggle | click **Pause** (then **Enable**) | Toast **"Disabled"** then **"Enabled"**; badge flips Live↔Paused. |
| 5 | Create a playbook | click **New playbook** | Modal with Name, Description, Trigger (dropdown), **Action sequence (JSON array)**, max runs/day, and Require-approval / Enabled toggles. |
| 6 | Negative: invalid JSON | put `not json` in the action box, Submit | Toast error **"Invalid action_sequence JSON: …"**. |
| 7 | Negative: empty name | clear Name, valid JSON, Submit | Toast error **"Name is required"**. |
| 8 | Valid create | Name `Test Playbook`, Trigger `intent_threshold`, action box `[{"type":"comment","goal":"acknowledge"}]`, Submit | Toast **"Playbook created"**; new card appears. |
| 9 | Edit it | **Edit** → change description → Save changes | Toast **"Playbook updated"**. |
| 10 | Delete it | **Delete** → confirm the browser prompt | Toast **"Playbook deleted"**; card disappears. |

### 6.6 Network (`/network`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Network | — | Header "Prospect Network". If Neo4j isn't configured, you may see a **"Coming Soon"** note for live warm paths and **"Postgres (cached)"** as the source. |
| 2 | Graph stats | — | Tiles: **Prospects, Co-activity edges, Customer anchors, Source**. |
| 3 | Prospects list | — | Seeded prospects (e.g. `@saas_founder_2025`) each with a **Memory** button. |
| 4 | Warm Paths | — | Cached warm-path cards (path length, strength score). |
| 5 | Open a prospect's memory | click **Memory** | A drawer opens. If Mem0 isn't configured, a notice says **"Mem0 not configured… local-only memory"**. Seeded memory entries are listed. |
| 6 | Add a memory | type a note, type `Context`, click **Save memory** | Toast **"Memory saved"**; the new entry appears in the list. |
| 7 | Search memory | type `budget`, click **Search** | The list filters; "Searched: …" appears. |

### 6.7 Analytics (`/analytics`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Analytics | — | Revenue/attribution dashboard: a **funnel** (signals → engagements → meetings → revenue), revenue-by-type, model performance, and an outcomes/attribution list — populated from seeded revenue outcomes. |
| 2 | Console check | — | No `[demoFallback]` if backend analytics are working. |

### 6.8 Integrations (`/integrations`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Integrations | — | An **AI Capability Matrix** with an **"X / Y configured"** badge and tiles per integration marked **Active** or **Soon** (with the env var names they need). Most show **Soon** unless you set those keys. |
| 2 | CRM section | — | **Salesforce** and **HubSpot** cards each show **Not Connected** (unless keys/seed say otherwise). |
| 3 | Open the Salesforce connect form | click **Connect** | Fields for **Access Token** and **Instance URL** appear; the Connect button is disabled until both are filled. |
| 4 | (Optional) Try connecting with dummy values | token `dummy`, url `https://x.my.salesforce.com` | Attempts to connect. Without valid creds it will fail gracefully (error toast / stays not-connected). Record the behavior. |
| 5 | HubSpot connect form | click **Connect**, eye icon | API-key field with a show/hide eye toggle. |
| 6 | Reddit card | — | Shows **Connected** with configured subreddits/keywords chips, and an **Edit Configuration** button → toast pointing you to Settings. |
| 7 | LinkedIn card | — | Shows **Coming Soon**; **Request Access** → error toast explaining it needs the browser extension + OAuth. |

### 6.9 Settings (`/settings`)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Settings | — | Sections: **ICP Configuration, Scoring Thresholds, Engagement Mode, Reddit Configuration, Notification Preferences, API Keys, Danger Zone**. Pre-filled from the org config. |
| 2 | Edit ICP | add an industry tag (type + Enter), change company stage, ACV range, geos, persona keywords, click **Save ICP Settings** | Toast **"Settings saved successfully"**. |
| 3 | Adjust scoring sliders | move **DM Threshold** / **Comment Threshold**, click **Save Scoring Settings** | Toast **"Settings saved successfully"**. |
| 4 | Engagement Mode | select **Mode B: Autonomous** (Demo is Pro) | On **Pro** it selects fine. Save → success toast. (On a Starter org it would be locked — see §8.) |
| 5 | Reddit config | add subreddit + keyword tags, **Save Reddit Settings** | Success toast. |
| 6 | Notifications | toggle the switches, **Save Notification Preferences** | Success toast. |
| 7 | API Keys | — | On **Pro** an API key is shown with show/hide + **Copy** (toast "API key copied…"). On Starter this section is **locked** (see §8). |
| 8 | Persistence | reload the page | Your saved ICP/scoring values are still there (came back from the backend). |

---

## 7. PART 3 — Full new-client lifecycle (run as **Client A**, Northwind)

This is the **complete end-to-end cycle** for a brand-new client, using live AI scoring
(your `ANTHROPIC_API_KEY` is set). Log in as `owner.northwind@example.com / Test1234!`.

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Confirm it's empty | open Dashboard & Signals | KPIs ~0; Signals feed empty / empty-state message. (This is the real, isolated state of a new org.) |
| 2 | Configure ICP | Settings → enter Client A values from §3.2 → **Save All Settings** | Toast **"Settings saved successfully"**. |
| 3 | Trigger ingestion | Signals → **Trigger Ingestion** → enable **HackerNews + GitHub**, keywords `data platform, analytics`, GitHub repo `apache/superset`, limit 10 → Submit | Modal closes; new signals begin appearing with status **new**. |
| 4 | Wait for scoring | refresh Signals after ~1–2 min | The AI pipeline (Celery + Claude) scores them: status moves **new → scored**, and a **score badge** appears. *(If the worker isn't running or no key, they stay `new`/score 0 — note that.)* |
| 5 | Inspect a scored signal | click it | Detail shows the live **score breakdown** and **receipts** (real quotes pulled from the ingested content). |
| 6 | Get an engagement draft | high-scoring signals generate an engagement; open **Engagement → Pending** | A draft outreach message exists for a qualifying signal. *(If none qualify, lower the DM/Comment thresholds in Settings and re-ingest, or use a signal you ignore-then-rescore.)* |
| 7 | Approve it | review the AI draft, optionally **Edit**, then **Approve & Queue** | Engagement → **approved**; pending count drops. |
| 8 | Send it | **Sent** tab → **Send** | State → **sent**, delivery "delivered". |
| 9 | Record the outcome | **Record Outcome** → §3.4 values (won, $36,000) → submit | Outcome saved. |
| 10 | See the impact | open **Analytics** and **Dashboard** | The funnel / pipeline / revenue figures now reflect your new outcome (no longer all zeros). |

✅ You have now exercised the entire value loop for one client: **ICP → ingest → AI
score → approve → send → outcome → revenue attribution.**

---

## 8. PART 4 — Multi-tenant isolation checks (Client A vs Client B)

This is the heart of "multiple client" testing: **a client must only ever see its own
data.** Keep the **Console open** the whole time and ignore any screen that logs
`[demoFallback]` (that's mock, not proof).

### 8.1 Set up distinguishable data in each client

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | As **Client A**, you already ingested HN/GitHub "data/analytics" signals (§7). | — | Client A's Signals are about data/analytics topics. |
| 2 | Log out, log in as **Client B** (`owner.vertex@example.com`). | — | Empty workspace. |
| 3 | As **Client B**, configure ICP with Client B values (§3.2) and ingest with **robotics/automation** keywords + repo `ros/ros`. | — | Client B's Signals are about robotics/automation topics. |

### 8.2 Verify isolation

| # | Check (logged in as) | What to look at | Expected response |
|---|---|---|---|
| 1 | **Client B** | Signals feed | Shows **only robotics/automation** signals. **None** of Client A's data/analytics signals appear. |
| 2 | **Client B** | Settings → ICP | Shows **Client B's** ICP (robotics), **not** Client A's. |
| 3 | **Client B** | Engagement / Analytics / Intelligence | Reflect only Client B's activity (or empty) — never Client A's engagement/outcome. |
| 4 | Switch to **Client A** | Signals feed | Shows **only data/analytics** signals; none of Client B's robotics signals. |
| 5 | **Client A** | the won deal from §7 | Visible in Client A's Analytics; **not** visible to Client B. |
| 6 | **Demo (Acme)** | any page | Shows Acme's rich seeded data, separate from A and B. |

> **Pass criteria:** no client ever sees another client's signals, settings,
> engagements, or revenue. **Any** cross-leakage is a critical Fail.
>
> **Caveat:** if a page shows the **same** content for A and B *and* logs
> `[demoFallback]`, that's the mock fallback, not a real isolation result — record it as
> "page on mock data" rather than "isolation pass/fail."

---

## 9. PART 5 — Plan & permission differences (Starter vs Pro)

New clients (A, B) are on **Starter**; Demo is **Pro**. Some features are gated.

### 9.1 Starter limitations (log in as Client A or B)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Settings → Engagement Mode → select **Mode B: Autonomous** | — | It's **locked**: a "Pro plan required" lock badge shows and clicking gives toast **"Autonomous mode requires Pro plan"**. Mode stays on **Approval**. |
| 2 | Settings → API Keys section | — | **Locked** state: "API access requires Pro plan" with a **View Plans** link (no key shown). |
| 3 | Compare with Demo (Pro) | log in as Demo, same two sections | Autonomous selectable; API key visible/copyable. |

### 9.2 Billing & upgrade flow (log in as Client A)

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open **Billing** | — | Current plan card shows **Starter $99/mo**, a **usage bar** (signals used / 500), and a **Compare Plans** table (Starter / Growth $399 / Pro $999). |
| 2 | Look at the plan buttons | — | Starter shows **"Current Plan"**; lower/equal plans are disabled ("Current or Lower"); higher plans show **Upgrade**. |
| 3 | Upgrade to **Growth** | click **Upgrade** under Growth | Button spins; toast **"Upgraded to growth plan!"**. Current plan flips to **Growth**. |
| 4 | Re-check Settings gating | Settings → API Keys / Autonomous | Some features unlock per the comparison table (e.g., AI agent with approval). Autonomous/API are **Pro-only**, so still locked until you upgrade to **Pro**. |
| 5 | Upgrade to **Pro** | Billing → Upgrade under Pro | Toast **"Upgraded to pro plan!"**; now Autonomous mode and API keys are unlocked in Settings. |
| 6 | Invoice history | scroll down on Billing | Shows invoices, or an empty-state ("No invoices yet…") for a new org. |

> Note: upgrades are **one-directional** in the UI (no downgrade button). After
> upgrading Client A to Pro you can't revert it from the UI; that's expected.

---

## 10. PART 6 — Team members & roles (⚠️ demo/mock surface)

> **Important:** the Team page currently runs on **mock/local data** (it calls
> `/org/*` endpoints that aren't implemented, so it falls back — you'll see a
> `[demoFallback]` warning, and changes are stored in your browser only, **not** the
> real backend). Test the **UI behavior**, but treat results as "demo only" and do not
> rely on them for real permission enforcement.

Log in as any owner (e.g. Demo). Open **/team**.

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | Open Team | — | Members table (mock data: a few members incl. "you"). As an **owner/admin** you see an **Invite member** button and per-row **⋯** actions. |
| 2 | Invite a member | **Invite member** → email `ana.manager@example.com`, role **manager** → **Send Invite** | Toast confirming the invite; the member appears in the table with the **manager** badge. |
| 3 | Invite more | repeat for `sam.sdr@example.com` (sdr) and `val.viewer@example.com` (viewer) | Each appears with its colored role badge. |
| 4 | Negative: invalid email | invite `bad-email` | Inline validation **"Please enter a valid email address"**; invite not sent. |
| 5 | Change a role | row **⋯** → **Change role** → pick **admin** | Toast **"Role updated successfully"**; badge changes. |
| 6 | Remove a member | row **⋯** → **Remove member** → confirm | Toast **"Member removed successfully"**; row disappears. |
| 7 | Self/permission rules | look at your own row | No **⋯** menu on **your own** row; non-admins don't see invite/actions at all. |

> Because this is browser-local mock data, the invited members and role changes will
> **reset** if you clear site data, and they are **not** shared between clients.

---

## 11. PART 7 — Negative & edge cases (consolidated)

| # | Scenario | How to trigger | Expected response |
|---|---|---|---|
| 1 | Wrong password | §5.2 | "Invalid email or password". |
| 2 | Duplicate signup | §5.5 | 409 "user already exists". |
| 3 | Short password / bad email / unticked ToS | §5.3 | Inline validation; submit blocked. |
| 4 | Protected route while logged out | log out, then visit http://localhost:3000/signals | Redirected to **/login**. |
| 5 | Session restore | while logged in, **refresh** the page | Brief "Loading…" spinner, then you stay logged in (token re-validated via `/auth/me`). |
| 6 | Empty new org | Client A before ingestion (§7 step 1) | Empty-state messages, zero KPIs — not an error. |
| 7 | Ignored signal | §6.2 step 6 | Signal leaves the active feed; filter by status **ignored** to find it. |
| 8 | Ingestion guardrails | §6.2 steps 8–9 | "Pick at least one source" / "Reddit source needs at least one subreddit + keyword". |
| 9 | Invalid playbook JSON | §6.5 step 6 | "Invalid action_sequence JSON". |
| 10 | Backend down → fallback | (optional) stop the backend container, reload a page | Pages render with **mock data** and the console logs `[demoFallback] …`. Confirms the safety net — and exactly the thing to watch for during real testing. |

---

## 12. Appendix A — Optional API testing via Swagger

Open http://localhost:8000/docs. Useful for confirming the backend independently of the
UI (no demo fallback at this layer — you see the real responses).

| # | Action | Dummy input | Expected response |
|---|---|---|---|
| 1 | `POST /api/v1/auth/login` → "Try it out" | `{"email":"demo@foresignal.io","password":"demo1234"}` | `200` with `access_token` + `refresh_token`. Copy the access token. |
| 2 | Click **Authorize** (top right) and paste the token | `Bearer <access_token>` | Subsequent calls are authenticated. |
| 3 | `GET /api/v1/auth/me` | — | `200` with the Demo user + `org_id`. |
| 4 | `GET /api/v1/signals` (or `/signals/`) | — | `200` with a paginated list of the Demo org's signals. |
| 5 | Repeat login with **Client A** and call `GET /signals` | Client A token | Returns **only Client A's** signals — backend-level proof of tenant isolation. |
| 6 | `GET /api/v1/integrations/status` | — | `200` listing each integration's configured/active state. |
| 7 | `GET /health` | — | `200` with DB + Redis status. |

> If an endpoint path 404s in Swagger, that's the real API contract — and explains why
> the matching UI page falls back to mock data.

---

## 13. Appendix B — Results log template

Copy this table and fill it in as you go.

| Area | Test ref | Pass/Fail | `[demoFallback]` seen? | Notes |
|---|---|---|---|---|
| Login | §5.1 | | | |
| Login negatives | §5.2 | | | |
| Signup Client A | §5.3 | | | |
| Verification email | §5.4 | | | |
| Duplicate email | §5.5 | | | |
| Signup Client B | §5.6 | | | |
| Dashboard | §6.1 | | | |
| Signals + ingestion | §6.2 | | | |
| Engagement queue | §6.3 | | | |
| Intelligence | §6.4 | | | |
| Playbooks | §6.5 | | | |
| Network/Memory | §6.6 | | | |
| Analytics | §6.7 | | | |
| Integrations | §6.8 | | | |
| Settings | §6.9 | | | |
| New-client lifecycle | §7 | | | |
| Isolation A vs B | §8 | | | |
| Plan gating | §9.1 | | | |
| Billing upgrade | §9.2 | | | |
| Team roles (mock) | §10 | | | |
| Negative cases | §11 | | | |
| API (Swagger) | §12 | | | |

---

## 14. Quick troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| Every page shows the same "Acme" data regardless of who you log in as | Backend down → demo fallback | Check `/health`; check `docker compose ps`; read backend logs. |
| Ingested signals never move past **new** / score 0 | Celery worker not running, or no `ANTHROPIC_API_KEY` | Ensure `celery_worker` is up; confirm the key in `.env`. |
| No verification email | Mailpit not running | Check http://localhost:8025 and the `mailpit` container. |
| Reddit ingestion returns nothing | No Apify token | Use HackerNews/GitHub for the cycle, or add `APIFY_API_TOKEN`. |
| Ports already in use | Local conflicts | Override `POSTGRES_HOST_PORT` / `REDIS_HOST_PORT` in `.env`. |
| Team changes vanish on reload | Team page is mock/local | Expected — it's not backed by the real API yet. |

---

*End of manual.*
