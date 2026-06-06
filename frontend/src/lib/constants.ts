export const QUERY_KEYS = {
  user: ["user"] as const,
  organization: ["organization"] as const,
  signals: ["signals"] as const,
  signal: (id: string) => ["signals", id] as const,
  engagements: ["engagements"] as const,
  engagement: (id: string) => ["engagements", id] as const,
  revenue: ["revenue"] as const,
  dashboard: ["dashboard"] as const,
  dashboardMetrics: ["dashboard", "metrics"] as const,
  dashboardFunnel: ["dashboard", "funnel"] as const,
  dashboardPlatforms: ["dashboard", "platforms"] as const,
  analytics: ["analytics"] as const,
  integrations: ["integrations"] as const,
  team: ["team"] as const,
  billing: ["billing"] as const,
} as const;

export const ROUTES = {
  login: "/login",
  signup: "/signup",
  dashboard: "/",
  signals: "/signals",
  engagement: "/engagement",
  intelligence: "/intelligence",
  playbooks: "/playbooks",
  network: "/network",
  analytics: "/analytics",
  integrations: "/integrations",
  team: "/team",
  billing: "/billing",
  settings: "/settings",
} as const;

export const PLAN_LIMITS = {
  starter: {
    signals_per_month: 500,
    max_users: 2,
    crm_write: false,
    autonomous_dm: false,
    analytics_full: false,
    api_access: false,
  },
  growth: {
    signals_per_month: 5000,
    max_users: 10,
    crm_write: true,
    autonomous_dm: false,
    analytics_full: true,
    api_access: false,
  },
  pro: {
    signals_per_month: -1,
    max_users: -1,
    crm_write: true,
    autonomous_dm: true,
    analytics_full: true,
    api_access: true,
  },
} as const;

export const SCORE_COLORS = {
  high: { min: 75, color: "#059669", label: "High", bg: "#ECFDF5" },
  medium: { min: 50, color: "#D97706", label: "Medium", bg: "#FFFBEB" },
  low: { min: 25, color: "#F59E0B", label: "Low", bg: "#FEF3C7" },
  none: { min: 0, color: "#94A3B8", label: "None", bg: "#F1F5F9" },
} as const;

export const SIGNAL_TYPES = [
  { value: "intent", label: "Intent" },
  { value: "engagement", label: "Engagement" },
  { value: "fit", label: "Fit" },
  { value: "timing", label: "Timing" },
  { value: "composite", label: "Composite" },
] as const;

export const SIGNAL_STATUSES = [
  { value: "new", label: "New" },
  { value: "scored", label: "Scored" },
  { value: "queued", label: "Queued" },
  { value: "executed", label: "Executed" },
  { value: "ignored", label: "Ignored" },
] as const;
