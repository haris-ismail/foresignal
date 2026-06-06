// ──────────────────────────────────────────
// Auth & User
// ──────────────────────────────────────────

export interface User {
  id: string;
  email: string;
  full_name: string;
  display_name: string | null;
  avatar_url: string | null;
  role: "owner" | "admin" | "manager" | "sdr" | "viewer";
  org_id: string;
  email_verified: boolean;
  is_active: boolean;
  is_verified: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  plan: "starter" | "growth" | "pro";
  signal_count_month: number;
  icp_config: Record<string, unknown> | null;
  scoring_config: Record<string, unknown> | null;
  crm_config: CRMConfig | null;
  created_at: string;
  updated_at?: string;
}

export interface CRMConfig {
  salesforce?: {
    access_token: string;
    instance_url: string;
    connected_at: string;
  };
  hubspot?: {
    api_key: string;
    connected_at: string;
  };
  last_sync_at?: string;
}

export interface Member {
  id: string;
  email: string;
  display_name: string | null;
  avatar_url: string | null;
  role: "owner" | "admin" | "manager" | "sdr" | "viewer";
  email_verified: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface InviteRequest {
  email: string;
  role: string;
}

export interface RoleUpdateRequest {
  role: string;
}

export interface OrgUpdateRequest {
  name?: string;
  icp_config?: Record<string, unknown>;
  scoring_config?: Record<string, unknown>;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}

export interface RegisterRequest {
  display_name: string;
  email: string;
  password: string;
  company_name: string;
  tos_accepted: boolean;
  privacy_accepted: boolean;
}

export interface LoginRequest {
  email: string;
  password: string;
}

// ──────────────────────────────────────────
// Signals
// ──────────────────────────────────────────

export interface SignalScore {
  overall: number;
  intent: number;
  engagement: number;
  fit: number;
  timing: number;
}

export interface Signal {
  id: string;
  org_id: string;
  account_name: string;
  account_domain: string | null;
  contact_name: string | null;
  contact_email: string | null;
  signal_type: "intent" | "engagement" | "fit" | "timing" | "composite";
  source: string;
  platform: string;
  title: string;
  description: string | null;
  score: SignalScore;
  raw_data: Record<string, unknown>;
  status: "new" | "reviewed" | "actioned" | "dismissed";
  assigned_to: string | null;
  created_at: string;
  updated_at: string;
}

// ──────────────────────────────────────────
// Engagement
// ──────────────────────────────────────────

export interface Engagement {
  id: string;
  org_id: string;
  account_name: string;
  contact_name: string | null;
  contact_email: string | null;
  engagement_type: "email" | "meeting" | "call" | "chat" | "social" | "web";
  platform: string;
  subject: string | null;
  summary: string | null;
  sentiment: "positive" | "neutral" | "negative";
  duration_minutes: number | null;
  occurred_at: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

// ──────────────────────────────────────────
// Revenue
// ──────────────────────────────────────────

export interface RevenueOutcome {
  outcome_id: string;
  signal_id: string;
  engagement_id: string | null;
  org_id: string;
  crm_opportunity_id: string | null;
  crm_contact_id: string | null;
  crm_platform: "salesforce" | "hubspot" | null;
  meeting_scheduled: boolean;
  meeting_at: string | null;
  opportunity_created: boolean;
  opportunity_value: number | null;
  closed_status: "open" | "won" | "lost" | null;
  close_date: string | null;
  revenue_amount: number | null;
  recorded_at: string;
}

export interface OutcomeCreateRequest {
  signal_id: string;
  engagement_id?: string;
  meeting_scheduled?: boolean;
  meeting_at?: string;
  opportunity_value?: number;
  closed_status?: string;
  crm_platform?: string;
}

// ──────────────────────────────────────────
// Dashboard / Analytics
// ──────────────────────────────────────────

export interface DashboardMetrics {
  total_signals_today: number;
  total_signals_week: number;
  high_score_signals_count: number;
  pending_approvals_count: number;
  engagement_sent_week: number;
  reply_rate: number;
  meeting_rate: number;
  pipeline_influenced: number;
  revenue_attributed: number;
}

export interface FunnelStage {
  stage: string;
  count: number;
  conversion_rate: number;
}

export interface PlatformBreakdown {
  platform: string;
  signals: number;
  engagements: number;
  meetings: number;
  revenue: number;
}

export interface ScoreDistribution {
  bucket: string;
  count: number;
}

export interface RevenueByType {
  intent_class: string;
  signals: number;
  revenue: number;
  avg_deal_size: number;
}

// ──────────────────────────────────────────
// Model Performance (Learning Agent)
// ──────────────────────────────────────────

export interface ModelPerformance {
  total_high_score_signals: number;
  meetings_from_high_score: number;
  revenue_from_high_score: number;
  total_outcomes: number;
  meeting_accuracy: number;
  revenue_accuracy: number;
  learning_active: boolean;
}

// ──────────────────────────────────────────
// Generic
// ──────────────────────────────────────────

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ApiError {
  detail: string;
  status_code: number;
}

// ──────────────────────────────────────────
// Market Intelligence Layer
// ──────────────────────────────────────────

export interface IntelligenceSignalCard {
  signal_id: string;
  platform: string;
  author_handle: string;
  company: string | null;
  content: string;
  url: string;
  score: number | null;
  buying_stage_v2: string;
  counter_signal_type: string | null;
  hijack_opportunity: string;
  competitor_mentions: string[];
  receipts: { items?: Array<Record<string, unknown>> } | null;
  suggested_citation: string | null;
}

export interface IntelligenceOverview {
  generated_at: string;
  summary: {
    signals_analyzed: number;
    pre_visit_count: number;
    counter_signal_count: number;
    hijack_opportunity_count: number;
    configured_integrations: number;
  };
  buying_stage_breakdown: Array<{ stage: string; count: number }>;
  competitor_mentions: Array<{ name: string; count: number }>;
  pre_visit_feed: IntelligenceSignalCard[];
  counter_signals: IntelligenceSignalCard[];
  hijack_opportunities: IntelligenceSignalCard[];
}

export interface IntegrationStatus {
  key: string;
  name: string;
  description: string;
  features: string[];
  required_env: string[];
  configured: boolean;
  coming_soon_message: string | null;
}

export interface IntegrationsStatusResponse {
  integrations: IntegrationStatus[];
  summary: {
    configured_count: number;
    total_count: number;
    coming_soon: string[];
  };
}

export interface Playbook {
  id: string;
  name: string;
  description: string | null;
  enabled: boolean;
  trigger_type: string;
  trigger_config: Record<string, unknown>;
  action_sequence: Array<Record<string, unknown>>;
  max_runs_per_day: number;
  require_human_approval: boolean;
  stats: {
    total_runs: number;
    successful_runs: number;
    meetings_booked: number;
    revenue_influenced: number;
  };
}

export interface NetworkOverview {
  neo4j_configured: boolean;
  graph_stats: {
    prospects: number;
    edges: number;
    customers: number;
    communities: number;
  } | null;
  prospects: Array<{
    id: string;
    author_handle: string;
    platform: string;
    display_name: string | null;
    company: string | null;
    role_title: string | null;
    last_seen_at: string | null;
  }>;
  warm_paths: Array<{
    id: string;
    prospect_id: string;
    path_nodes: unknown[];
    path_edges: unknown[];
    path_length: number;
    strength_score: number;
    last_computed_at: string;
  }>;
  live_warm_paths: Array<{
    prospect_id: string | null;
    target_handle: string | null;
    bridge_handle: string | null;
    bridge_id: string | null;
    strength_score: number;
    source: string;
  }>;
  coming_soon: string | null;
}

export interface ProspectMemoryItem {
  id: string;
  prospect_id: string;
  memory_type: string;
  content: string;
  context: Record<string, unknown> | null;
  source_signal_id: string | null;
  mem0_id: string | null;
  created_at: string;
}

export interface ProspectMemoryResponse {
  mem0_configured: boolean;
  items: ProspectMemoryItem[];
  remote_items: Array<Record<string, unknown>>;
  query_used: string | null;
  coming_soon: string | null;
}

export interface IntelligenceHeatmapItem {
  platform: string;
  hot: number;
  warm: number;
  cool: number;
}
