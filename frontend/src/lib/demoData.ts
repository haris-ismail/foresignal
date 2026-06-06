import type { Organization, Member, DashboardMetrics, FunnelStage, PlatformBreakdown, ScoreDistribution, RevenueByType, ModelPerformance, RevenueOutcome, PaginatedResponse } from "@/types";
import type { CRMStatusResponse, SalesforceConnectRequest, HubSpotConnectRequest, CRMSyncRequest, CRMSyncResponse } from "@/api/crm";
import type { PlanInfoResponse, InvoiceItem, UpgradeResponse } from "@/api/billing";
import type { SignalDetailResponse, SignalListParams, SignalResponse, SignalStatsResponse, ManualIngestRequest } from "@/api/signals";
import type { EngagementListParams, EngagementResponse, EngagementStatsResponse } from "@/api/engagement";

const STORAGE_KEYS = {
  org: "foresignal.demo.org",
  crm: "foresignal.demo.crm",
  signals: "foresignal.demo.signals",
  engagements: "foresignal.demo.engagements",
  outcomes: "foresignal.demo.outcomes",
  team: "foresignal.demo.team",
  notifications: "foresignal.demo.notifications",
} as const;

export const DEMO_CREDENTIALS = {
  email: "demo@foresignal.io",
  password: "demo1234",
  company: "Acme SaaS Inc.",
  plan: "Pro",
} as const;

export interface DemoNotification {
  id: string;
  title: string;
  message: string;
  href: string;
  category: "signal" | "engagement" | "billing" | "integration";
  created_at: string;
  read: boolean;
}

const ISO_NOW = "2026-04-06T20:35:00Z";

const initialOrganization: Organization = {
  id: "org_demo_acme",
  name: "Acme SaaS Inc.",
  slug: "acme-saas",
  plan: "pro",
  signal_count_month: 318,
  icp_config: {
    industries: ["B2B SaaS", "Sales Tech", "RevOps"],
    company_stage: "Series B",
    acv_min: 12000,
    acv_max: 120000,
    target_geos: ["North America", "United Kingdom"],
    persona_keywords: ["VP Sales", "Head of Revenue", "RevOps"],
    subreddits: ["SaaS", "sales", "salesforce", "startups"],
    keywords: ["looking for crm", "need sales automation", "switching from hubspot"],
    notifications: {
      high_score_alerts: true,
      daily_digest: true,
      weekly_summary: true,
    },
  },
  scoring_config: {
    dm_threshold: 79,
    comment_threshold: 58,
    engagement_mode: "approval",
  },
  crm_config: {
    salesforce: {
      access_token: "sf_demo_token",
      instance_url: "https://acme-demo.my.salesforce.com",
      connected_at: "2026-04-04T12:00:00Z",
    },
    last_sync_at: "2026-04-06T18:20:00Z",
  },
  created_at: "2026-01-05T09:00:00Z",
  updated_at: ISO_NOW,
};

const initialCRMStatus: CRMStatusResponse = {
  salesforce: {
    connected: true,
    instance_url: "https://acme-demo.my.salesforce.com",
    connected_at: "2026-04-04T12:00:00Z",
  },
  hubspot: {
    connected: false,
    instance_url: null,
    connected_at: null,
  },
  last_sync_at: "2026-04-06T18:20:00Z",
};

const initialSignals: SignalDetailResponse[] = [
  {
    signal_id: "sig_001",
    org_id: initialOrganization.id,
    platform: "reddit",
    content:
      "We are replacing HubSpot for a 40-person SDR team and need stronger pipeline analytics plus better LinkedIn workflow support. Any recommendations for tools that surface real buying intent?",
    url: "https://reddit.com/r/sales/comments/demo001",
    author_handle: "revops_alex",
    author_role: "Head of Revenue Operations",
    company: "Northstar Cloud",
    engagement_context: "post",
    platform_metadata: {
      subreddit: "sales",
      score: 187,
      num_comments: 32,
      upvote_ratio: 0.93,
    },
    source_timestamp: "2026-04-06T18:55:00Z",
    ingestion_timestamp: "2026-04-06T19:04:00Z",
    dedup_hash: "hash_sig_001",
    status: "queued",
    created_at: "2026-04-06T19:04:00Z",
    score: {
      id: "score_001",
      signal_id: "sig_001",
      overall_score: 91,
      icp_match_score: 89,
      authority_score: 86,
      intent_score: 94,
      urgency_score: 83,
      revenue_potential_score: 90,
      intent_class: "evaluating",
      pain_point: "Outgrown current CRM and needs stronger analytics",
      buying_stage: "evaluation",
      competitive_mentions: ["HubSpot"],
      scored_at: "2026-04-06T19:06:00Z",
    },
    engagements: [
      {
        id: "eng_hist_001",
        signal_id: "sig_001",
        action_type: "comment",
        content: "Queued for tailored comment draft based on CRM migration intent.",
        performed_by: "foresignal-agent",
        performed_at: "2026-04-06T19:10:00Z",
      },
    ],
  },
  {
    signal_id: "sig_002",
    org_id: initialOrganization.id,
    platform: "linkedin",
    content:
      "Our board wants us to shift from outbound volume to signal-led prospecting. We need something that flags active evaluation conversations before they fill out a demo form.",
    url: "https://linkedin.com/feed/update/urn:li:activity:demo002",
    author_handle: "maya-chen-cro",
    author_role: "CRO",
    company: "FlowMetrics",
    engagement_context: "post",
    platform_metadata: {
      likes: 214,
      comments: 18,
      reposts: 6,
    },
    source_timestamp: "2026-04-06T16:10:00Z",
    ingestion_timestamp: "2026-04-06T16:20:00Z",
    dedup_hash: "hash_sig_002",
    status: "scored",
    created_at: "2026-04-06T16:20:00Z",
    score: {
      id: "score_002",
      signal_id: "sig_002",
      overall_score: 84,
      icp_match_score: 82,
      authority_score: 92,
      intent_score: 81,
      urgency_score: 73,
      revenue_potential_score: 85,
      intent_class: "planning",
      pain_point: "Needs proactive signal-based prospecting",
      buying_stage: "research",
      competitive_mentions: ["6sense", "Demandbase"],
      scored_at: "2026-04-06T16:25:00Z",
    },
    engagements: [],
  },
  {
    signal_id: "sig_003",
    org_id: initialOrganization.id,
    platform: "reddit",
    content:
      "Anyone else frustrated that Salesforce reporting still needs manual cleanup? We are evaluating a rev intelligence layer because forecast confidence is terrible right now.",
    url: "https://reddit.com/r/salesforce/comments/demo003",
    author_handle: "forecast_jordan",
    author_role: "VP Sales",
    company: "SummitOps",
    engagement_context: "comment",
    platform_metadata: {
      subreddit: "salesforce",
      score: 124,
      num_comments: 14,
      upvote_ratio: 0.88,
    },
    source_timestamp: "2026-04-05T22:12:00Z",
    ingestion_timestamp: "2026-04-05T22:25:00Z",
    dedup_hash: "hash_sig_003",
    status: "new",
    created_at: "2026-04-05T22:25:00Z",
    score: null,
    engagements: [],
  },
  {
    signal_id: "sig_004",
    org_id: initialOrganization.id,
    platform: "linkedin",
    content:
      "We are comparing Apollo, Salesloft, and signal-first workflow tools for our EMEA launch. Need something that helps our reps prioritize warm opportunities fast.",
    url: "https://linkedin.com/feed/update/urn:li:activity:demo004",
    author_handle: "nina-rodriguez-growth",
    author_role: "VP Growth",
    company: "BeaconIQ",
    engagement_context: "post",
    platform_metadata: {
      likes: 91,
      comments: 9,
      reposts: 3,
    },
    source_timestamp: "2026-04-04T14:40:00Z",
    ingestion_timestamp: "2026-04-04T14:52:00Z",
    dedup_hash: "hash_sig_004",
    status: "executed",
    created_at: "2026-04-04T14:52:00Z",
    score: {
      id: "score_004",
      signal_id: "sig_004",
      overall_score: 88,
      icp_match_score: 80,
      authority_score: 78,
      intent_score: 93,
      urgency_score: 76,
      revenue_potential_score: 89,
      intent_class: "comparing",
      pain_point: "Needs faster prioritization for international expansion",
      buying_stage: "decision",
      competitive_mentions: ["Apollo", "Salesloft"],
      scored_at: "2026-04-04T14:58:00Z",
    },
    engagements: [
      {
        id: "eng_hist_004",
        signal_id: "sig_004",
        action_type: "dm",
        content: "Shared a concise comparison framework and offered a walkthrough.",
        performed_by: "demo@foresignal.io",
        performed_at: "2026-04-04T15:15:00Z",
      },
    ],
  },
];

const primarySignal = initialSignals[0]!;
const secondarySignal = initialSignals[1]!;
const executedSignal = initialSignals[3]!;

const initialEngagements: EngagementResponse[] = [
  {
    engagement_id: "eng_001",
    signal_id: "sig_001",
    org_id: initialOrganization.id,
    assigned_to: "demo@foresignal.io",
    action_type: "comment",
    state: "queued",
    guardrail_snapshot: null,
    content_generated:
      "You may want a signal-led workflow layered on top of your CRM migration so reps can focus on active evaluation threads instead of cold list building.",
    content_final: null,
    approved_by: null,
    approved_at: null,
    sent_at: null,
    delivery_status: null,
    reply_received: false,
    reply_at: null,
    escalation_count: 0,
    created_at: "2026-04-06T19:12:00Z",
    signal_content: primarySignal.content,
    signal_platform: primarySignal.platform,
    signal_author_handle: primarySignal.author_handle,
    signal_url: primarySignal.url,
    signal_score: 91,
  },
  {
    engagement_id: "eng_002",
    signal_id: "sig_004",
    org_id: initialOrganization.id,
    assigned_to: "demo@foresignal.io",
    action_type: "dm",
    state: "sent",
    guardrail_snapshot: null,
    content_generated:
      "Happy to share a practical framework for choosing between engagement platforms and signal-first workflows for your EMEA team.",
    content_final:
      "Happy to share a simple decision framework our customers use when comparing Apollo, Salesloft, and signal-led workflows for regional launches.",
    approved_by: "demo@foresignal.io",
    approved_at: "2026-04-04T15:05:00Z",
    sent_at: "2026-04-04T15:15:00Z",
    delivery_status: "delivered",
    reply_received: true,
    reply_at: "2026-04-04T18:10:00Z",
    escalation_count: 0,
    created_at: "2026-04-04T15:00:00Z",
    signal_content: executedSignal.content,
    signal_platform: executedSignal.platform,
    signal_author_handle: executedSignal.author_handle,
    signal_url: executedSignal.url,
    signal_score: 88,
  },
  {
    engagement_id: "eng_003",
    signal_id: "sig_002",
    org_id: initialOrganization.id,
    assigned_to: "demo@foresignal.io",
    action_type: "dm",
    state: "approved",
    guardrail_snapshot: null,
    content_generated:
      "If you are moving toward signal-led prospecting, there is a clean way to operationalize that without ripping out your current SDR motion.",
    content_final:
      "If you are moving toward signal-led prospecting, there is a clean way to operationalize that without ripping out your current SDR motion.",
    approved_by: "demo@foresignal.io",
    approved_at: "2026-04-06T17:00:00Z",
    sent_at: null,
    delivery_status: null,
    reply_received: false,
    reply_at: null,
    escalation_count: 0,
    created_at: "2026-04-06T16:35:00Z",
    signal_content: secondarySignal.content,
    signal_platform: secondarySignal.platform,
    signal_author_handle: secondarySignal.author_handle,
    signal_url: secondarySignal.url,
    signal_score: 84,
  },
];

const initialOutcomes: RevenueOutcome[] = [
  {
    outcome_id: "out_001",
    signal_id: "sig_004",
    engagement_id: "eng_002",
    org_id: initialOrganization.id,
    crm_opportunity_id: "OPP-2381",
    crm_contact_id: "CON-884",
    crm_platform: "salesforce",
    meeting_scheduled: true,
    meeting_at: "2026-04-08T14:00:00Z",
    opportunity_created: true,
    opportunity_value: 42000,
    closed_status: "open",
    close_date: null,
    revenue_amount: null,
    recorded_at: "2026-04-05T09:30:00Z",
  },
];

const initialTeam: Member[] = [
  {
    id: "user_demo_owner",
    email: "demo@foresignal.io",
    display_name: "Ava Martinez",
    avatar_url: null,
    role: "owner",
    email_verified: true,
    last_login_at: "2026-04-06T20:10:00Z",
    created_at: "2026-01-05T09:00:00Z",
  },
  {
    id: "user_demo_manager",
    email: "noah@acmesaas.io",
    display_name: "Noah Patel",
    avatar_url: null,
    role: "manager",
    email_verified: true,
    last_login_at: "2026-04-06T16:40:00Z",
    created_at: "2026-02-10T10:00:00Z",
  },
  {
    id: "user_demo_sdr",
    email: "zoe@acmesaas.io",
    display_name: "Zoe Bennett",
    avatar_url: null,
    role: "sdr",
    email_verified: true,
    last_login_at: "2026-04-06T15:05:00Z",
    created_at: "2026-02-18T08:30:00Z",
  },
  {
    id: "user_demo_viewer",
    email: "finance@acmesaas.io",
    display_name: "Finance Viewer",
    avatar_url: null,
    role: "viewer",
    email_verified: true,
    last_login_at: null,
    created_at: "2026-03-12T11:15:00Z",
  },
];

const initialNotifications: DemoNotification[] = [
  {
    id: "notif_001",
    title: "High-intent signal detected",
    message: "Northstar Cloud is actively evaluating CRM replacements.",
    href: "/signals",
    category: "signal",
    created_at: "2026-04-06T19:08:00Z",
    read: false,
  },
  {
    id: "notif_002",
    title: "Engagement ready for approval",
    message: "A new comment draft is waiting in the engagement queue.",
    href: "/engagement",
    category: "engagement",
    created_at: "2026-04-06T19:14:00Z",
    read: false,
  },
  {
    id: "notif_003",
    title: "Salesforce sync completed",
    message: "Demo workspace synced 7 account updates from Salesforce.",
    href: "/integrations",
    category: "integration",
    created_at: "2026-04-06T18:20:00Z",
    read: true,
  },
  {
    id: "notif_004",
    title: "Pro workspace active",
    message: "All advanced analytics and API features are enabled for this demo account.",
    href: "/billing",
    category: "billing",
    created_at: "2026-04-05T09:00:00Z",
    read: true,
  },
];

const invoices: InvoiceItem[] = [
  {
    id: "inv_2026_03",
    date: "2026-03-01T00:00:00Z",
    amount: 999,
    status: "paid",
    plan: "Pro",
  },
  {
    id: "inv_2026_02",
    date: "2026-02-01T00:00:00Z",
    amount: 999,
    status: "paid",
    plan: "Pro",
  },
];

function readStore<T>(key: string, fallback: T): T {
  const raw = localStorage.getItem(key);
  if (!raw) {
    return fallback;
  }

  try {
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

function writeStore<T>(key: string, value: T): T {
  localStorage.setItem(key, JSON.stringify(value));
  return value;
}

function planLimits(plan: Organization["plan"]) {
  if (plan === "starter") {
    return {
      signals_per_month: 500,
      max_users: 2,
      crm_write: false,
      autonomous_dm: false,
      analytics_full: false,
      api_access: false,
    };
  }

  if (plan === "growth") {
    return {
      signals_per_month: 5000,
      max_users: 10,
      crm_write: true,
      autonomous_dm: false,
      analytics_full: true,
      api_access: false,
    };
  }

  return {
    signals_per_month: -1,
    max_users: -1,
    crm_write: true,
    autonomous_dm: true,
    analytics_full: true,
    api_access: true,
  };
}

function paginate<T>(items: T[], page: number = 1, pageSize: number = 20): PaginatedResponse<T> {
  const start = (page - 1) * pageSize;
  const slice = items.slice(start, start + pageSize);
  return {
    items: slice,
    total: items.length,
    page,
    page_size: pageSize,
    total_pages: Math.max(1, Math.ceil(items.length / pageSize)),
  };
}

export function getDemoOrganization(): Organization {
  return readStore(STORAGE_KEYS.org, initialOrganization);
}

export function updateDemoOrganization(
  payload: Partial<Organization>
): Organization {
  const next = {
    ...getDemoOrganization(),
    ...payload,
    updated_at: ISO_NOW,
  };
  return writeStore(STORAGE_KEYS.org, next);
}

export function getDemoPlanInfo(): PlanInfoResponse {
  const org = getDemoOrganization();
  const limits = planLimits(org.plan);
  const percentage =
    limits.signals_per_month === -1
      ? 12
      : Math.round((org.signal_count_month / limits.signals_per_month) * 100);

  return {
    plan: org.plan,
    plan_id: `plan_${org.plan}`,
    org_name: org.name,
    org_id: org.id,
    signal_count_month: org.signal_count_month,
    price: org.plan === "starter" ? 99 : org.plan === "growth" ? 399 : 999,
    limits,
    usage_percentage: percentage,
  };
}

export function upgradeDemoPlan(plan: "growth" | "pro"): UpgradeResponse {
  const current = getDemoOrganization();
  updateDemoOrganization({ plan });
  return {
    previous_plan: current.plan,
    new_plan: plan,
    price: plan === "growth" ? 399 : 999,
    limits: planLimits(plan),
  };
}

export function getDemoInvoices(): InvoiceItem[] {
  return invoices;
}

export function getDemoCRMStatus(): CRMStatusResponse {
  return readStore(STORAGE_KEYS.crm, initialCRMStatus);
}

export function connectDemoSalesforce(
  payload: SalesforceConnectRequest
): CRMSyncResponse {
  writeStore(STORAGE_KEYS.crm, {
    ...getDemoCRMStatus(),
    salesforce: {
      connected: true,
      instance_url: payload.instance_url,
      connected_at: ISO_NOW,
    },
    last_sync_at: ISO_NOW,
  });
  updateDemoOrganization({
    crm_config: {
      ...(getDemoOrganization().crm_config || {}),
      salesforce: {
        access_token: payload.access_token,
        instance_url: payload.instance_url,
        connected_at: ISO_NOW,
      },
      last_sync_at: ISO_NOW,
    },
  });
  return {
    success: true,
    message: "Salesforce connected in demo mode",
    details: { mode: "demo" },
  };
}

export function connectDemoHubSpot(
  payload: HubSpotConnectRequest
): CRMSyncResponse {
  writeStore(STORAGE_KEYS.crm, {
    ...getDemoCRMStatus(),
    hubspot: {
      connected: true,
      instance_url: null,
      connected_at: ISO_NOW,
    },
    last_sync_at: ISO_NOW,
  });
  updateDemoOrganization({
    crm_config: {
      ...(getDemoOrganization().crm_config || {}),
      hubspot: {
        api_key: payload.api_key,
        connected_at: ISO_NOW,
      },
      last_sync_at: ISO_NOW,
    },
  });
  return {
    success: true,
    message: "HubSpot connected in demo mode",
    details: { mode: "demo" },
  };
}

export function disconnectDemoCRM(
  platform: "salesforce" | "hubspot"
): CRMSyncResponse {
  const status = getDemoCRMStatus();
  writeStore(STORAGE_KEYS.crm, {
    ...status,
    [platform]: {
      connected: false,
      instance_url: null,
      connected_at: null,
    },
    last_sync_at: ISO_NOW,
  });
  return {
    success: true,
    message: `${platform} disconnected in demo mode`,
    details: { mode: "demo" },
  };
}

export function syncDemoCRM(payload?: CRMSyncRequest): CRMSyncResponse {
  writeStore(STORAGE_KEYS.crm, {
    ...getDemoCRMStatus(),
    last_sync_at: ISO_NOW,
  });
  return {
    success: true,
    message: "Demo sync completed",
    details: { crm_platform: payload?.crm_platform || "all", mode: "demo" },
  };
}

export function getDemoSignals(): SignalDetailResponse[] {
  return readStore(STORAGE_KEYS.signals, initialSignals);
}

function setDemoSignals(signals: SignalDetailResponse[]): SignalDetailResponse[] {
  return writeStore(STORAGE_KEYS.signals, signals);
}

export function listDemoSignals(
  params: SignalListParams = {}
): PaginatedResponse<SignalResponse> {
  let signals = [...getDemoSignals()];

  if (params.platform) {
    signals = signals.filter((signal) => signal.platform === params.platform);
  }
  if (params.status) {
    signals = signals.filter((signal) => signal.status === params.status);
  }
  if (params.search) {
    const term = params.search.toLowerCase();
    signals = signals.filter(
      (signal) =>
        signal.content.toLowerCase().includes(term) ||
        signal.author_handle.toLowerCase().includes(term) ||
        (signal.company || "").toLowerCase().includes(term)
    );
  }
  if (params.intent_class) {
    signals = signals.filter(
      (signal) => signal.score?.intent_class === params.intent_class
    );
  }
  if (params.min_score !== undefined) {
    signals = signals.filter(
      (signal) => (signal.score?.overall_score || 0) >= params.min_score!
    );
  }
  if (params.max_score !== undefined) {
    signals = signals.filter(
      (signal) => (signal.score?.overall_score || 0) <= params.max_score!
    );
  }

  signals.sort((a, b) => b.created_at.localeCompare(a.created_at));
  return paginate(
    signals,
    params.page || 1,
    params.page_size || 20
  );
}

export function getDemoSignal(signalId: string): SignalDetailResponse {
  const signal = getDemoSignals().find((item) => item.signal_id === signalId);
  if (!signal) {
    throw new Error("Signal not found");
  }
  return signal;
}

export function getDemoSignalStats(): SignalStatsResponse {
  const signals = getDemoSignals();
  return {
    total: signals.length,
    by_status: signals.reduce<Record<string, number>>((acc, signal) => {
      acc[signal.status] = (acc[signal.status] || 0) + 1;
      return acc;
    }, {}),
    by_platform: signals.reduce<Record<string, number>>((acc, signal) => {
      acc[signal.platform] = (acc[signal.platform] || 0) + 1;
      return acc;
    }, {}),
    high_score_count: signals.filter((signal) => (signal.score?.overall_score || 0) >= 80).length,
  };
}

export function ignoreDemoSignal(signalId: string): void {
  const updated = getDemoSignals().map((signal) =>
    signal.signal_id === signalId ? { ...signal, status: "ignored" as const } : signal
  );
  setDemoSignals(updated);
}

export function ingestDemoSignals(request: ManualIngestRequest): void {
  const subs = request.subreddits ?? [];
  const kws = request.keywords ?? [];
  const seed = `${subs[0] || "sales"}-${kws[0] || "crm"}`;
  const next: SignalDetailResponse = {
    signal_id: `sig_${Date.now()}`,
    org_id: initialOrganization.id,
    platform: "reddit",
    content: `Fresh demo ingestion hit from r/${subs[0] || "sales"} about "${kws[0] || "crm"}". This simulated item keeps the workflow interactive even when the backend worker is offline.`,
    url: `https://reddit.com/r/${subs[0] || "sales"}/comments/${seed}`,
    author_handle: "demo_signal_bot",
    author_role: "Revenue Operations Lead",
    company: "Frontier Metrics",
    engagement_context: "post",
    platform_metadata: {
      subreddit: subs[0] || "sales",
      keywords: kws,
      limit: request.limit || 50,
    },
    source_timestamp: ISO_NOW,
    ingestion_timestamp: ISO_NOW,
    dedup_hash: `hash_${seed}`,
    status: "new",
    created_at: ISO_NOW,
    score: null,
    engagements: [],
  };
  setDemoSignals([next, ...getDemoSignals()]);
}

export function getDemoEngagements(): EngagementResponse[] {
  return readStore(STORAGE_KEYS.engagements, initialEngagements);
}

function setDemoEngagements(engagements: EngagementResponse[]): EngagementResponse[] {
  return writeStore(STORAGE_KEYS.engagements, engagements);
}

export function listDemoEngagements(
  params: EngagementListParams = {}
): PaginatedResponse<EngagementResponse> {
  let engagements = [...getDemoEngagements()];
  if (params.state) {
    engagements = engagements.filter((item) => item.state === params.state);
  }
  if (params.action_type) {
    engagements = engagements.filter((item) => item.action_type === params.action_type);
  }
  engagements.sort((a, b) => b.created_at.localeCompare(a.created_at));
  return paginate(engagements, params.page || 1, params.page_size || 20);
}

export function listDemoEngagementQueue(
  page: number,
  pageSize: number
): PaginatedResponse<EngagementResponse> {
  const queued = getDemoEngagements().filter((item) => item.state === "queued");
  queued.sort((a, b) => b.created_at.localeCompare(a.created_at));
  return paginate(queued, page, pageSize);
}

export function getDemoEngagementStats(): EngagementStatsResponse {
  const engagements = getDemoEngagements();
  const sent = engagements.filter((item) => item.state === "sent");
  const replied = engagements.filter((item) => item.reply_received);

  return {
    total: engagements.length,
    by_state: engagements.reduce<Record<string, number>>((acc, item) => {
      acc[item.state] = (acc[item.state] || 0) + 1;
      return acc;
    }, {}),
    by_action_type: engagements.reduce<Record<string, number>>((acc, item) => {
      acc[item.action_type] = (acc[item.action_type] || 0) + 1;
      return acc;
    }, {}),
    sent_today: sent.length,
    reply_rate: sent.length ? Math.round((replied.length / sent.length) * 100) : 0,
  };
}

function patchDemoEngagement(
  engagementId: string,
  patch: Partial<EngagementResponse>
): EngagementResponse {
  let updatedItem: EngagementResponse | null = null;
  const updated = getDemoEngagements().map((item) => {
    if (item.engagement_id !== engagementId) {
      return item;
    }
    updatedItem = { ...item, ...patch };
    return updatedItem;
  });
  if (!updatedItem) {
    throw new Error("Engagement not found");
  }
  setDemoEngagements(updated);
  return updatedItem;
}

export function createDemoEngagement(signalId: string): EngagementResponse {
  const signal = getDemoSignal(signalId);
  const engagement: EngagementResponse = {
    engagement_id: `eng_${Date.now()}`,
    signal_id: signal.signal_id,
    org_id: signal.org_id,
    assigned_to: DEMO_CREDENTIALS.email,
    action_type: "comment",
    state: "queued",
    guardrail_snapshot: null,
    content_generated:
      "Thoughtful draft generated from the underlying signal. Review and approve before sending.",
    content_final: null,
    approved_by: null,
    approved_at: null,
    sent_at: null,
    delivery_status: null,
    reply_received: false,
    reply_at: null,
    escalation_count: 0,
    created_at: ISO_NOW,
    signal_content: signal.content,
    signal_platform: signal.platform,
    signal_author_handle: signal.author_handle,
    signal_url: signal.url,
    signal_score: signal.score?.overall_score || null,
  };
  setDemoEngagements([engagement, ...getDemoEngagements()]);
  return engagement;
}

export function approveDemoEngagement(
  engagementId: string,
  contentFinal?: string
): EngagementResponse {
  return patchDemoEngagement(engagementId, {
    state: "approved",
    content_final: contentFinal || null,
    approved_by: DEMO_CREDENTIALS.email,
    approved_at: ISO_NOW,
  });
}

export function rejectDemoEngagement(engagementId: string): EngagementResponse {
  return patchDemoEngagement(engagementId, {
    state: "rejected",
  });
}

export function sendDemoEngagement(engagementId: string): EngagementResponse {
  return patchDemoEngagement(engagementId, {
    state: "sent",
    sent_at: ISO_NOW,
    delivery_status: "delivered",
  });
}

export function recordDemoReply(engagementId: string): EngagementResponse {
  return patchDemoEngagement(engagementId, {
    state: "awaiting_reply",
    reply_received: true,
    reply_at: ISO_NOW,
  });
}

export function getDemoOutcomes(): RevenueOutcome[] {
  return readStore(STORAGE_KEYS.outcomes, initialOutcomes);
}

function setDemoOutcomes(outcomes: RevenueOutcome[]): RevenueOutcome[] {
  return writeStore(STORAGE_KEYS.outcomes, outcomes);
}

export function createDemoOutcome(
  payload: Partial<RevenueOutcome> & { signal_id: string; engagement_id?: string }
): RevenueOutcome {
  const outcome: RevenueOutcome = {
    outcome_id: `out_${Date.now()}`,
    signal_id: payload.signal_id,
    engagement_id: payload.engagement_id || null,
    org_id: initialOrganization.id,
    crm_opportunity_id: `OPP-${Math.floor(Math.random() * 9000 + 1000)}`,
    crm_contact_id: `CON-${Math.floor(Math.random() * 900 + 100)}`,
    crm_platform: (payload.crm_platform as RevenueOutcome["crm_platform"]) || "salesforce",
    meeting_scheduled: Boolean(payload.meeting_scheduled),
    meeting_at: payload.meeting_at || null,
    opportunity_created: Boolean(payload.opportunity_value),
    opportunity_value: payload.opportunity_value || null,
    closed_status: (payload.closed_status as RevenueOutcome["closed_status"]) || "open",
    close_date: null,
    revenue_amount:
      payload.closed_status === "won" ? payload.opportunity_value || 0 : null,
    recorded_at: ISO_NOW,
  };
  setDemoOutcomes([outcome, ...getDemoOutcomes()]);
  return outcome;
}

export function listDemoOutcomes(
  page: number,
  pageSize: number
): PaginatedResponse<RevenueOutcome> {
  const outcomes = [...getDemoOutcomes()].sort((a, b) =>
    b.recorded_at.localeCompare(a.recorded_at)
  );
  return paginate(outcomes, page, pageSize);
}

export function getDemoDashboardMetrics(): DashboardMetrics {
  const signals = getDemoSignals();
  const engagements = getDemoEngagements();
  const outcomes = getDemoOutcomes();
  const sent = engagements.filter((item) => item.state === "sent");
  const replies = engagements.filter((item) => item.reply_received);
  const revenue = outcomes.reduce(
    (sum, item) => sum + (item.revenue_amount || item.opportunity_value || 0),
    0
  );

  return {
    total_signals_today: signals.filter((item) => item.created_at.startsWith("2026-04-06")).length,
    total_signals_week: signals.length + 18,
    high_score_signals_count: signals.filter((item) => (item.score?.overall_score || 0) >= 80).length,
    pending_approvals_count: engagements.filter((item) => item.state === "queued").length,
    engagement_sent_week: sent.length,
    reply_rate: sent.length ? Math.round((replies.length / sent.length) * 100) : 0,
    meeting_rate: 34,
    pipeline_influenced: revenue,
    revenue_attributed: revenue,
  };
}

export function getDemoFunnel(): FunnelStage[] {
  return [
    { stage: "Signals", count: 336, conversion_rate: 100 },
    { stage: "Qualified", count: 118, conversion_rate: 35 },
    { stage: "Queued", count: 46, conversion_rate: 39 },
    { stage: "Sent", count: 28, conversion_rate: 61 },
    { stage: "Meetings", count: 11, conversion_rate: 39 },
    { stage: "Pipeline", count: 7, conversion_rate: 64 },
  ];
}

export function getDemoPlatformBreakdown(): PlatformBreakdown[] {
  return [
    { platform: "reddit", signals: 214, engagements: 29, meetings: 8, revenue: 128000 },
    { platform: "linkedin", signals: 122, engagements: 17, meetings: 6, revenue: 91000 },
  ];
}

export function getDemoScoreDistribution(): ScoreDistribution[] {
  return [
    { bucket: "0-9", count: 2 },
    { bucket: "10-19", count: 6 },
    { bucket: "20-29", count: 12 },
    { bucket: "30-39", count: 18 },
    { bucket: "40-49", count: 24 },
    { bucket: "50-59", count: 41 },
    { bucket: "60-69", count: 56 },
    { bucket: "70-79", count: 68 },
    { bucket: "80-89", count: 74 },
    { bucket: "90-99", count: 35 },
  ];
}

export function getDemoRevenueByType(): RevenueByType[] {
  return [
    { intent_class: "evaluating", signals: 74, revenue: 121000, avg_deal_size: 30250 },
    { intent_class: "comparing", signals: 61, revenue: 72000, avg_deal_size: 24000 },
    { intent_class: "planning", signals: 45, revenue: 26000, avg_deal_size: 13000 },
    { intent_class: "complaining", signals: 32, revenue: 14000, avg_deal_size: 7000 },
  ];
}

export function getDemoModelPerformance(): ModelPerformance {
  return {
    total_high_score_signals: 93,
    meetings_from_high_score: 21,
    revenue_from_high_score: 184000,
    total_outcomes: getDemoOutcomes().length,
    meeting_accuracy: 79,
    revenue_accuracy: 72,
    learning_active: true,
  };
}

export function getDemoTeamMembers(): Member[] {
  return readStore(STORAGE_KEYS.team, initialTeam);
}

export function inviteDemoTeamMember(email: string, role: Member["role"]): { detail: string } {
  const members = getDemoTeamMembers();
  if (members.some((member) => member.email.toLowerCase() === email.toLowerCase())) {
    throw new Error("A team member with that email already exists.");
  }
  writeStore(STORAGE_KEYS.team, [
    {
      id: `user_${Date.now()}`,
      email,
      display_name: (email.split("@")[0] ?? email).replace(/\./g, " "),
      avatar_url: null,
      role,
      email_verified: false,
      last_login_at: null,
      created_at: ISO_NOW,
    },
    ...members,
  ]);
  return { detail: `Invitation prepared for ${email} in demo mode.` };
}

export function updateDemoTeamMemberRole(userId: string, role: Member["role"]): Member {
  let updated: Member | null = null;
  const members = getDemoTeamMembers().map((member) => {
    if (member.id !== userId) {
      return member;
    }
    updated = { ...member, role };
    return updated;
  });
  if (!updated) {
    throw new Error("Team member not found.");
  }
  writeStore(STORAGE_KEYS.team, members);
  return updated;
}

export function removeDemoTeamMember(userId: string): void {
  writeStore(
    STORAGE_KEYS.team,
    getDemoTeamMembers().filter((member) => member.id !== userId)
  );
}

export function getDemoNotifications(): DemoNotification[] {
  return readStore(STORAGE_KEYS.notifications, initialNotifications);
}

export function markDemoNotificationRead(notificationId: string): void {
  writeStore(
    STORAGE_KEYS.notifications,
    getDemoNotifications().map((notification) =>
      notification.id === notificationId
        ? { ...notification, read: true }
        : notification
    )
  );
}
