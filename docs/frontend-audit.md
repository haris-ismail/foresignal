# Frontend ↔ Backend Audit

A page-by-page audit of every frontend module, checking:
1. Does the page call the right backend endpoints? (✓ all 200)
2. Are new backend fields (added during the build-up) surfaced on the page?
3. Are buttons / forms wired to real mutations or stubbed?
4. Does the page reflect true state, or fall through to demo data?

**Critical context — demo fallback**: every API call goes through
`withDemoFallback` (in [lib/demoMode.ts](../frontend/src/lib/demoMode.ts)),
which catches 404/405/500/501/502/503/504 and silently returns mock data from
[lib/demoData.ts](../frontend/src/lib/demoData.ts). When the backend works
(as it does now) every call returns 200 → real data flows. But this also
means that if the backend ever breaks for these status codes, the UI will
look fine but show stale mocks. Worth knowing.

**Endpoint smoke** (all hit with the demo token): 29/29 returned 200. Endpoint
routing is correct; below issues are all about what the UI *renders* or
*omits*, not what it requests.

---

## 1. Auth (Login + Signup)

**Endpoints used**:
- `POST /api/v1/auth/login` ✓
- `POST /api/v1/auth/register` ✓
- `GET /api/v1/auth/me` ✓ (AuthBootstrap on reload)
- `POST /api/v1/auth/refresh` ✓ (axios interceptor on 401)
- `GET /api/v1/auth/google` (gated by integration status; returns 503 when unconfigured)

**State reflection**: ✅ real. Tokens stored in `authStore` + localStorage. Refresh rotation now works (we added jti+Redis denylist in cleanup pass).

**Findings**:
- ✅ `GoogleOAuthButton` exists and is rendered on LoginForm; clicking it navigates to `/api/v1/auth/google` which returns 503 since Google creds are empty. **Bug surface**: button should be hidden or disabled when `integrations_status.google.configured === false`. Currently it's always shown and clicking it produces a 503 page.

---

## 2. Dashboard ([DashboardPage.tsx](../frontend/src/pages/DashboardPage.tsx))

**Endpoints used**:
- `GET /api/v1/analytics/dashboard` ✓
- `GET /api/v1/analytics/funnel?days=30` ✓
- `GET /api/v1/engagement/queue?page_size=5` ✓ (for "Pending approval" panel)

**State reflection**: ✅ real — KPI numbers match `/analytics/dashboard` payload.

**Findings**: no issues.

---

## 3. Signals ([SignalsPage.tsx](../frontend/src/pages/SignalsPage.tsx))

**Endpoints used**:
- `GET /api/v1/signals/?page=...&filters` ✓
- `GET /api/v1/signals/stats` ✓
- `GET /api/v1/signals/{id}` ✓
- `PATCH /api/v1/signals/{id}/ignore` ✓
- `POST /api/v1/signals/ingest` ✓

**State reflection**: ✅ real signal data is rendered, including HN+GitHub platform badges (added in Phase 3).

**Findings — issues here**:
1. ⚠️ **Platform filter dropdown only has Reddit + LinkedIn** ([line 261-262](../frontend/src/pages/SignalsPage.tsx#L261-L262)). HackerNews and GitHub signals are returned by the API and rendered in the feed, but cannot be filtered to. Should add `<option value="hackernews">HackerNews</option>` and `<option value="github">GitHub</option>`.
2. ⚠️ **Stats card "Reddit / LinkedIn"** ([line 182-187](../frontend/src/pages/SignalsPage.tsx#L182-L187)) hard-codes two platforms. With 47 HN + 6 GitHub + 37 Reddit + 15 LinkedIn signals in the DB, the card hides the largest platform from the user. Should either show all four or be relabeled "Top platform".
3. ⚠️ **Ingestion modal hard-codes `platform: "reddit"`** ([line 50](../frontend/src/pages/SignalsPage.tsx#L50)). Only accepts subreddits + keywords. The backend now supports `sources: ["hackernews", "github", "reddit"]` + `hn_feeds` + `github_repos` (Phase 3). The modal works by accident because the backend falls back to org `icp_config` defaults, but the user isn't shown the new sources.
4. 🔧 SignalCard correctly renders HN + GitHub icons + context (Phase 3 work).

---

## 4. Engagement ([EngagementPage.tsx](../frontend/src/pages/EngagementPage.tsx))

**Endpoints used**:
- `GET /api/v1/engagement/stats` ✓
- `GET /api/v1/engagement/queue?page=N` ✓
- `GET /api/v1/engagement/?state=sent` ✓
- `GET /api/v1/engagement/?state=approved` ✓
- `PATCH /api/v1/engagement/{id}/approve` ✓
- `PATCH /api/v1/engagement/{id}/reject` ✓
- `POST /api/v1/engagement/{id}/send` ✓

**State reflection**: ✅ real engagements. State machine flows (queued → approved → sent) reflect actual DB. `delivery_status` is shown ([line 479-482](../frontend/src/pages/EngagementPage.tsx#L479-L482)).

**Findings — issues here**:
1. ⚠️ **`guardrail_snapshot` field is fetched but never rendered**. We added this in cleanup pass CP5 (B6.4) — JSONB column persisting `passed`, `eval_score`, `rubric`, `citation_detected`, etc. The reviewer can't see *why* a draft was acceptable. The `EngagementResponse` interface in [api/engagement.ts](../frontend/src/api/engagement.ts) doesn't even include the field. Should add to the TS type and surface in `ApprovalCard` (badge + tooltip with rubric breakdown).
2. ✅ `recordReply` API call exists and the hook is exported, but no UI button calls it. The "reply received" flag stays `false` forever from the UI. Should add a "Reply received" button on `awaiting_reply` state engagements.

---

## 5. Intelligence ([IntelligencePage.tsx](../frontend/src/pages/IntelligencePage.tsx))

**Endpoints used**:
- `GET /api/v1/intelligence/overview` ✓

**State reflection**: ✅ real — buying-stage mix, competitor mentions, pre-visit feed all populated from real Claude extractions.

**Findings — issues**:
1. ⚠️ **`/intelligence/receipts` is NOT called** despite being in the API client ([api/intelligence.ts](../frontend/src/api/intelligence.ts) `getSignalReceipts`). The "Pre-Visit Feed" uses `data.pre_visit_feed` from `/overview` (which only returns 8 items), not the dedicated `/receipts` endpoint. Functional but limited.
2. ⚠️ **`/intelligence/heatmap` is not called at all**. The hot/warm/cool platform heatmap exists on the backend (verified 200) but no frontend code consumes it. Would be a useful visual addition.
3. 🔧 `data?.pre_visit_feed.length === 0` check uses optional chaining wrong — if `data` is undefined, this evaluates `undefined === 0` (false). Minor: empty state may not show on initial load.

---

## 6. Network ([NetworkPage.tsx](../frontend/src/pages/NetworkPage.tsx))

**Endpoints used**:
- `GET /api/v1/network/overview` ✓

**State reflection**: ❌ **partial — only renders the Postgres `warm_paths` field, ignoring the new `live_warm_paths` from Neo4j and `graph_stats`** (both added in Phase 8).

**Findings — major gaps**:
1. ⚠️ **`graph_stats` not rendered**. The backend returns `{prospects: 112, edges: 183, customers: 3, communities: 0}` — none of it is shown. Should be a header strip ("Graph: 112 prospects · 183 edges · 3 customer anchors").
2. ⚠️ **`live_warm_paths` not rendered**. The page only iterates the legacy `warm_paths` (from the Postgres `warm_paths` table — seeded data). The real Neo4j-computed warm paths returned in `live_warm_paths` (e.g. `dormento → hn_evangelist · strength=1.0`) are dropped on the floor.
3. ⚠️ **Prospect Memory section doesn't exist**. The backend has `GET /api/v1/network/prospects/{id}/memory?q=...` (with the new `q` param from CP9) and `POST` to write memories. No UI surfaces these. Add a "View memory" expand panel on each prospect card.
4. ⚠️ **`coming_soon` banner shows even when Neo4j IS configured**. Logic: `{data?.coming_soon && ...}`. The backend correctly returns `coming_soon: null` when Neo4j is up — verified — so this should be fine. But if Neo4j is reachable but errors, the banner won't show even though the data is dead. Minor.

---

## 7. Playbooks ([PlaybooksPage.tsx](../frontend/src/pages/PlaybooksPage.tsx))

**Endpoints used**:
- `GET /api/v1/playbooks/` ✓
- `POST /api/v1/playbooks/{id}/simulate` ✓

**State reflection**: ✅ real (3 seeded playbooks + 1 from our pytest run rendered).

**Findings — gaps**:
1. ⚠️ **No CRUD UI**. Backend now has `POST /` (create), `PATCH /{id}` (toggle/edit), `DELETE /{id}` (added in cleanup pass CP13 / B9.4). Frontend only lists + simulates. Pages a rep would want:
   - "New playbook" button → modal with name, trigger_type, action_sequence builder.
   - Per-card "Enable / Disable" toggle (currently the status badge is read-only).
   - Per-card "Edit" + "Delete" buttons.
2. ⚠️ **Runs history not surfaced**. `/api/v1/playbooks/runs` exists and returns the execution_log per run; no UI shows it. Add a "Recent runs" panel under each playbook.
3. 🔧 Status badge always shows green "Live" or "Paused" but the styling for "Paused" is the same green ("success") — visually misleading.

---

## 8. Analytics ([AnalyticsPage.tsx](../frontend/src/pages/AnalyticsPage.tsx))

**Endpoints used**:
- `GET /api/v1/analytics/dashboard` ✓
- `GET /api/v1/analytics/funnel?days=N` ✓
- `GET /api/v1/analytics/platforms?days=N` ✓
- `GET /api/v1/analytics/score-distribution` ✓
- `GET /api/v1/analytics/revenue-by-type?days=N` ✓
- `GET /api/v1/analytics/model-performance` ✓

**State reflection**: ✅ real, all six endpoints feed live charts.

**Findings**: no issues. (B9.1 funnel clamp fix means conversion rates are now ≤100% — the chart no longer shows nonsense numbers like 400%.)

---

## 9. Billing ([BillingPage.tsx](../frontend/src/pages/BillingPage.tsx))

**Endpoints used**:
- `GET /api/v1/billing/plan` ✓
- `POST /api/v1/billing/upgrade` ✓

**State reflection**: ✅ real (`signal_count_month` now increments live since CP2/B9.2 — usage bar reflects actual usage).

**Findings — gaps**:
1. ⚠️ **`/billing/invoices` is NOT called** even though it's defined in the API client ([api/billing.ts:80](../frontend/src/api/billing.ts#L80)). The invoices section ([line 397](../frontend/src/pages/BillingPage.tsx#L397)) shows a static "No invoices yet" string. Backend currently returns `[]` (stub) so the empty state is correct *today*, but the moment Stripe lands, this UI won't update.
2. 🔧 Plan prices in `PLAN_META` ([line 54-58](../frontend/src/pages/BillingPage.tsx#L54-L58)) are hard-coded (99/399/999); should come from the API to be the source of truth.

---

## 10. Integrations ([IntegrationsPage.tsx](../frontend/src/pages/IntegrationsPage.tsx))

**Endpoints used**:
- `GET /api/v1/integrations/status` ✓

**State reflection**: ✅ real. Shows 12 of 14 configured (HackerNews + GitHub were added in Phase 3; the page reflects them).

**Findings**: no major issues.

---

## 11. Team ([TeamPage.tsx](../frontend/src/pages/TeamPage.tsx))

**Endpoints used**:
- `GET /api/v1/org/members` ✓
- `POST /api/v1/org/invite` ✓
- `PATCH /api/v1/org/members/{id}/role` ✓
- `DELETE /api/v1/org/members/{id}` ✓

**State reflection**: ✅ real (we verified `/org/members` returns 200).

**Findings**: no issues with wiring. Note that `send_invite_email` (after CP12) now lands in Mailpit; the invite flow is now fully observable end-to-end.

---

## 12. Settings ([SettingsPage.tsx](../frontend/src/pages/SettingsPage.tsx))

**Endpoints used**:
- `GET /api/v1/org/` ✓
- `PATCH /api/v1/org/` ✓
- `GET /api/v1/billing/plan` ✓

**State reflection**: ✅ real.

**Findings**: no major issues.

---

## Summary

### What works ✅
- Routing is correct: every page calls the right endpoint, every endpoint returns 200.
- All Phase 1–9 backend changes are at least reachable from the frontend.
- Auth, Dashboard, Analytics, Billing, Integrations, Team, Settings, Intelligence (overview), Engagement (state machine), Signals (CRUD), Playbooks (simulate) work end-to-end with live data.
- HN + GitHub signal cards render with proper icons after Phase 3.
- `delivery_status` shown on engagements after CP12.
- `signal_count_month` usage bar reflects real usage after CP2/B9.2.

### Frontend changes needed to reflect everything we built

Sorted by impact:

| # | Page | Missing | Impact |
|---|---|---|---|
| 1 | **Network** | `live_warm_paths` (real Neo4j paths) + `graph_stats` not rendered | high — Phase 8's headline feature is invisible |
| 2 | **Network** | Prospect memory UI doesn't exist at all (GET + POST endpoints unused) | high — Mem0 work in Phase 8 + CP8/CP9 has no UI |
| 3 | **Playbooks** | No create / edit / delete / toggle UI; runs history not shown | high — CP13/B9.4 is backend-only |
| 4 | **Engagement** | `guardrail_snapshot` not surfaced (no audit panel) | medium — CP5/B6.4 audit trail invisible |
| 5 | **Signals** | Platform filter + stats card hide HN+GitHub | medium — confusing UX |
| 6 | **Signals** | Ingestion modal only takes Reddit subreddits, not `sources/hn_feeds/github_repos` | medium — Phase 3 multi-source not exposed |
| 7 | **Auth** | Google OAuth button always shown; clicking when unconfigured → 503 page | low — should gate on integration status |
| 8 | **Engagement** | `recordReply` API exists but no button calls it | low — replies can't be marked from UI |
| 9 | **Intelligence** | `/heatmap` endpoint not consumed (hot/warm/cool platform breakdown unused) | low — extra data, not wrong data |
| 10 | **Intelligence** | `/receipts` endpoint not consumed (uses subset from `/overview`) | low — fewer items displayed |
| 11 | **Billing** | `/invoices` defined but not called (UI shows static empty state) | low — backend currently stubs `[]` anyway |
| 12 | **Playbooks** | "Paused" badge styled identically to "Live" | trivial |

### Observability gotcha
- `withDemoFallback` catches 404/500/503 and switches to mock data **silently**. If a backend endpoint regresses with one of these codes, the page will look correct but show stale mocks. Worth either logging a warning when the fallback fires, or removing it now that the backend is real.

### Net assessment
**Routing is solid; surfacing of new backend capabilities is the gap.** No page shows incorrect data given what it asks for — but several pages don't ask for everything the backend now provides, and a few drop new fields on the floor. The biggest visual misses are the Network page (Neo4j live paths invisible) and Playbooks (CRUD only on the backend).

---

## Fix pass — resolution

All 12 audit items addressed in one pass. Frontend `tsc -b && vite build` clean; backend pytest still green (27 passed); E2E smoke 21/21.

| # | Resolution |
|---|---|
| 1 | **Network**: `graph_stats` row + `live_warm_paths` panel rendered. Badge shows "Neo4j live" vs "Postgres cache". Legacy `warm_paths` kept as fallback when live is empty. |
| 2 | **Network**: prospect cards now have a "Memory" button that opens a slide-over drawer. Shows local + remote (Mem0) memories, supports semantic search via `?q=...`, lets the rep add new memory with type selector. |
| 3 | **Playbooks**: full CRUD modal (name, trigger_type select, action_sequence JSON, max runs, approval/enabled toggles). Per-card buttons: Simulate, Pause/Enable, Edit, Runs (drawer), Delete (with confirm). Runs drawer shows execution_log JSON. |
| 4 | **Engagement**: new `GuardrailPanel` between message editor and action buttons; shows pass/block status, eval_score, rubric breakdown, citation status, and which provider scored it. |
| 5 | **Signals**: filter dropdown now lists all four platforms. Stats card replaced with "Top platforms" showing top-3 by count. Ingestion modal rebuilt with source checkboxes (HN/GitHub/Reddit), conditional fields per source, and GitHub repos input. |
| 6 | **Auth**: `GoogleOAuthButton` now reads integration status and returns `null` when Google isn't configured. No more dead-end 503 redirects. |
| 7 | **Engagement**: "Mark reply received" button on `sent` engagements with no reply yet. Wires `useRecordReply`. |
| 8 | **Intelligence**: feed now consumes `/intelligence/receipts` (20 items, ranked) with `/overview.pre_visit_feed` as fallback. New "Platform Heatmap" panel renders `/intelligence/heatmap` as a stacked hot/warm/cool bar per platform. |
| 9 | **Billing**: invoices fetched via `getInvoices` and rendered as a styled list (id, date, plan, amount, status badge). Empty state preserved. |
| 10 | **Demo fallback**: `withDemoFallback` now `console.warn`s the URL + status code when it activates, so the inevitable "wait, that data looks too clean" moment is debuggable instead of mysterious. |
| 11/12 | **Playbooks badge**: "Paused" uses muted gray; "Live" stays green. |

### New code added
- `frontend/src/types/index.ts` — `NetworkOverview.graph_stats`, `NetworkOverview.live_warm_paths`, `ProspectMemoryItem`, `ProspectMemoryResponse`, `IntelligenceHeatmapItem`
- `frontend/src/api/intelligence.ts` — `getIntelligenceHeatmap`, `getPlaybookRuns`, `createPlaybook`, `updatePlaybook`, `deletePlaybook`, `getProspectMemory`, `createProspectMemory`
- `frontend/src/api/engagement.ts` — `GuardrailSnapshot` type + field on `EngagementResponse`
- `frontend/src/api/signals.ts` — extended `ManualIngestRequest` with `sources`, `hn_feeds`, `github_repos`
- `frontend/src/hooks/useIntelligence.ts` — `useIntelligenceHeatmap`, `usePlaybookRuns`, `useCreatePlaybook`, `useUpdatePlaybook`, `useDeletePlaybook`, `useProspectMemory`, `useCreateProspectMemory`
- `frontend/src/components/engagement/ApprovalCard.tsx` — `GuardrailPanel` component
- Pages: `NetworkPage.tsx`, `PlaybooksPage.tsx` fully rewritten; `EngagementPage.tsx`, `SignalsPage.tsx`, `IntelligencePage.tsx`, `BillingPage.tsx`, `GoogleOAuthButton.tsx`, `lib/demoMode.ts` updated.

### Verified post-fix
- `tsc -b && vite build` ✓ (only the existing 1 MB main-chunk warning, unrelated to these changes)
- Backend pytest: 27 passed, 1 conditional skip
- E2E smoke: 21/21 passed (217 signals across all 4 platforms, 159 Neo4j prospects, 228 edges)
- All 29 endpoints still 200

### What still requires user action (out of scope for this fix pass)
- Pasting real keys for SendGrid / Reddit / LangSmith / Braintrust / HubSpot / Salesforce (user opted to skip during cleanup; the UI is now ready to reflect them when they arrive).
- The 1 MB main bundle warning — code-splitting per route would cut it ~3x. Not blocking.
