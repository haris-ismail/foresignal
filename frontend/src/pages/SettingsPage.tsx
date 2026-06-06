import { useState, useEffect, useCallback } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Settings,
  Target,
  SlidersHorizontal,
  Radio,
  MessageSquare,
  Bell,
  Key,
  X,
  Save,
  Loader2,
  Copy,
  Eye,
  EyeOff,
  Shield,
  RefreshCw,
  Lock,
  Info,
  Github,
  Newspaper,
} from "lucide-react";
import { QUERY_KEYS } from "@/lib/constants";
import { getOrganization, updateOrganization } from "@/api/settings";
import { getPlanInfo } from "@/api/billing";
import type { Organization, OrgUpdateRequest } from "@/types";
import type { PlanInfoResponse } from "@/api/billing";

// ── Types ───────────────────────────────────────────────────

interface ICPConfig {
  industries: string[];
  company_stage: string;
  acv_min: number;
  acv_max: number;
  target_geos: string[];
  persona_keywords: string[];
  subreddits: string[];
  keywords: string[];
  hn_keywords: string[];
  github_repos: string[];
}

interface ScoringConfig {
  dm_threshold: number;
  comment_threshold: number;
  engagement_mode: "approval" | "autonomous";
}

interface NotificationPrefs {
  high_score_alerts: boolean;
  daily_digest: boolean;
  weekly_summary: boolean;
}

const DEFAULT_ICP: ICPConfig = {
  industries: [],
  company_stage: "Series A",
  acv_min: 0,
  acv_max: 100000,
  target_geos: [],
  persona_keywords: [],
  subreddits: [],
  keywords: [],
  hn_keywords: [],
  github_repos: [],
};

const DEFAULT_SCORING: ScoringConfig = {
  dm_threshold: 75,
  comment_threshold: 50,
  engagement_mode: "approval",
};

const COMPANY_STAGES = [
  "Seed",
  "Series A",
  "Series B",
  "Series C",
  "Series D+",
  "Public",
];

// ── Tag Input Component ─────────────────────────────────────

function TagInput({
  tags,
  onTagsChange,
  placeholder,
}: {
  tags: string[];
  onTagsChange: (tags: string[]) => void;
  placeholder: string;
}) {
  const [input, setInput] = useState("");

  // Commit whatever is currently typed as a tag. Called on Enter/comma AND on
  // blur, so clicking "Save" without first pressing Enter still captures the
  // pending value instead of silently discarding it.
  const commitInput = () => {
    const value = input.trim().replace(/,/g, "");
    if (value && !tags.includes(value)) {
      onTagsChange([...tags, value]);
    }
    setInput("");
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if ((e.key === "Enter" || e.key === ",") && input.trim()) {
      e.preventDefault();
      commitInput();
    }
    if (e.key === "Backspace" && !input && tags.length > 0) {
      onTagsChange(tags.slice(0, -1));
    }
  };

  const removeTag = (tagToRemove: string) => {
    onTagsChange(tags.filter((t) => t !== tagToRemove));
  };

  return (
    <div className="flex min-h-[38px] flex-wrap items-center gap-1.5 rounded-lg border border-[var(--border)] bg-white px-2.5 py-1.5 transition-colors focus-within:border-[var(--primary)] focus-within:ring-1 focus-within:ring-[var(--primary)]">
      {tags.map((tag) => (
        <span
          key={tag}
          className="inline-flex items-center gap-1 rounded-md bg-[var(--primary)]/10 px-2 py-0.5 text-xs font-medium text-[var(--primary)]"
        >
          {tag}
          <button
            type="button"
            onClick={() => removeTag(tag)}
            className="rounded-full p-0.5 transition-colors hover:bg-[var(--primary)]/20"
          >
            <X size={10} />
          </button>
        </span>
      ))}
      <input
        type="text"
        value={input}
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={handleKeyDown}
        onBlur={commitInput}
        placeholder={tags.length === 0 ? placeholder : ""}
        className="min-w-[120px] flex-1 border-none bg-transparent text-sm text-[var(--text-primary)] outline-none placeholder:text-[var(--text-muted)]"
      />
    </div>
  );
}

// ── Slider Component ────────────────────────────────────────

function ThresholdSlider({
  label,
  value,
  onChange,
  description,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  description: string;
}) {
  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <label className="text-sm font-medium text-[var(--text-primary)]">
          {label}
        </label>
        <span className="rounded-md bg-slate-100 px-2 py-0.5 text-sm font-semibold text-[var(--text-primary)]">
          {value}
        </span>
      </div>
      <input
        type="range"
        min={0}
        max={100}
        value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="h-2 w-full cursor-pointer appearance-none rounded-full bg-slate-200 accent-[var(--primary)]"
      />
      <p className="text-xs text-[var(--text-muted)]">{description}</p>
    </div>
  );
}

// ── Toggle Component ────────────────────────────────────────

function Toggle({
  checked,
  onChange,
  label,
  description,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  label: string;
  description?: string;
}) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div>
        <p className="text-sm font-medium text-[var(--text-primary)]">{label}</p>
        {description && (
          <p className="mt-0.5 text-xs text-[var(--text-muted)]">{description}</p>
        )}
      </div>
      <button
        type="button"
        onClick={() => onChange(!checked)}
        className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full transition-colors ${
          checked ? "bg-[var(--primary)]" : "bg-slate-200"
        }`}
      >
        <span
          className={`inline-block h-3.5 w-3.5 rounded-full bg-white shadow transition-transform ${
            checked ? "translate-x-[18px]" : "translate-x-[3px]"
          }`}
        />
      </button>
    </div>
  );
}

// ── Section Wrapper ─────────────────────────────────────────

function Section({
  icon: Icon,
  title,
  description,
  children,
  iconColor = "text-slate-500",
  iconBg = "bg-slate-100",
}: {
  icon: typeof Settings;
  title: string;
  description: string;
  children: React.ReactNode;
  iconColor?: string;
  iconBg?: string;
}) {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
      <div className="border-b border-[var(--border)] p-5">
        <div className="flex items-center gap-2.5">
          <div className={`flex h-8 w-8 items-center justify-center rounded-lg ${iconBg}`}>
            <Icon size={16} className={iconColor} />
          </div>
          <div>
            <h2 className="text-base font-semibold text-[var(--text-primary)]">
              {title}
            </h2>
            <p className="text-xs text-[var(--text-muted)]">{description}</p>
          </div>
        </div>
      </div>
      <div className="p-5">{children}</div>
    </div>
  );
}

// ── Main Component ──────────────────────────────────────────

export default function SettingsPage() {
  const queryClient = useQueryClient();

  // ── Fetch org + plan info ───────────────────────────────
  const { data: org, isLoading: orgLoading } = useQuery<Organization>({
    queryKey: QUERY_KEYS.organization,
    queryFn: getOrganization,
  });

  const { data: planInfo } = useQuery<PlanInfoResponse>({
    queryKey: QUERY_KEYS.billing,
    queryFn: getPlanInfo,
  });

  const currentPlan = planInfo?.plan ?? org?.plan ?? "starter";
  const isProPlan = currentPlan === "pro";

  // ── Local State ─────────────────────────────────────────
  const [icp, setIcp] = useState<ICPConfig>(DEFAULT_ICP);
  const [scoring, setScoring] = useState<ScoringConfig>(DEFAULT_SCORING);
  const [notifications, setNotifications] = useState<NotificationPrefs>({
    high_score_alerts: true,
    daily_digest: false,
    weekly_summary: true,
  });
  const [showApiKey, setShowApiKey] = useState(false);
  const [apiKey] = useState("sp_live_xK9mN2pQ7rT4vW8yB1cD3fG5hJ6kL0");

  // ── Hydrate from org data ───────────────────────────────
  useEffect(() => {
    if (org) {
      const orgIcp = (org.icp_config ?? {}) as Partial<ICPConfig>;
      setIcp({
        industries: orgIcp.industries ?? [],
        company_stage: orgIcp.company_stage ?? "Series A",
        acv_min: orgIcp.acv_min ?? 0,
        acv_max: orgIcp.acv_max ?? 100000,
        target_geos: orgIcp.target_geos ?? [],
        persona_keywords: orgIcp.persona_keywords ?? [],
        subreddits: orgIcp.subreddits ?? [],
        keywords: orgIcp.keywords ?? [],
        hn_keywords: orgIcp.hn_keywords ?? [],
        github_repos: orgIcp.github_repos ?? [],
      });

      const orgScoring = (org.scoring_config ?? {}) as Partial<ScoringConfig>;
      setScoring({
        dm_threshold: orgScoring.dm_threshold ?? 75,
        comment_threshold: orgScoring.comment_threshold ?? 50,
        engagement_mode: orgScoring.engagement_mode ?? "approval",
      });

      const orgNotifs = (org.icp_config as Record<string, unknown> | null)?.notifications as Partial<NotificationPrefs> | undefined;
      if (orgNotifs) {
        setNotifications({
          high_score_alerts: orgNotifs.high_score_alerts ?? true,
          daily_digest: orgNotifs.daily_digest ?? false,
          weekly_summary: orgNotifs.weekly_summary ?? true,
        });
      }
    }
  }, [org]);

  // ── Mutations ───────────────────────────────────────────
  const updateMutation = useMutation({
    mutationFn: (data: OrgUpdateRequest) => updateOrganization(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.organization });
      toast.success("Settings saved successfully");
    },
    onError: () => {
      toast.error("Failed to save settings. Please try again.");
    },
  });

  // ── Save Handlers ───────────────────────────────────────
  const saveICP = useCallback(() => {
    updateMutation.mutate({
      icp_config: {
        ...icp,
        notifications,
      },
    });
  }, [icp, notifications, updateMutation]);

  const saveScoring = useCallback(() => {
    updateMutation.mutate({
      scoring_config: scoring as unknown as Record<string, unknown>,
    });
  }, [scoring, updateMutation]);

  const saveAll = useCallback(() => {
    updateMutation.mutate({
      icp_config: {
        ...icp,
        notifications,
      },
      scoring_config: scoring as unknown as Record<string, unknown>,
    });
  }, [icp, scoring, notifications, updateMutation]);

  const copyApiKey = () => {
    navigator.clipboard.writeText(apiKey);
    toast.success("API key copied to clipboard");
  };

  if (orgLoading) {
    return (
      <div className="flex h-64 items-center justify-center">
        <Loader2 size={24} className="animate-spin text-[var(--text-muted)]" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-slate-500/10">
            <Settings size={20} className="text-slate-500" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
              Settings
            </h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Configure your organization preferences and integrations
            </p>
          </div>
        </div>
        <button
          onClick={saveAll}
          disabled={updateMutation.isPending}
          className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
        >
          {updateMutation.isPending ? (
            <Loader2 size={14} className="animate-spin" />
          ) : (
            <Save size={14} />
          )}
          Save All Settings
        </button>
      </div>

      {/* ICP Configuration */}
      <Section
        icon={Target}
        title="ICP Configuration"
        description="Define your Ideal Customer Profile to improve signal scoring and targeting"
        iconColor="text-emerald-600"
        iconBg="bg-emerald-50"
      >
        <div className="space-y-5">
          {/* Industry Tags */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Industry Tags
            </label>
            <TagInput
              tags={icp.industries}
              onTagsChange={(tags) => setIcp({ ...icp, industries: tags })}
              placeholder="Type an industry and press Enter (e.g. SaaS, Fintech)"
            />
          </div>

          {/* Company Stage */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Company Stage
            </label>
            <select
              value={icp.company_stage}
              onChange={(e) => setIcp({ ...icp, company_stage: e.target.value })}
              className="w-full max-w-xs rounded-lg border border-[var(--border)] bg-white px-3 py-2 text-sm text-[var(--text-primary)] outline-none transition-colors focus:border-[var(--primary)] focus:ring-1 focus:ring-[var(--primary)]"
            >
              {COMPANY_STAGES.map((stage) => (
                <option key={stage} value={stage}>
                  {stage}
                </option>
              ))}
            </select>
          </div>

          {/* ACV Range */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              ACV Range
            </label>
            <div className="flex items-center gap-3">
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-sm text-[var(--text-muted)]">
                  $
                </span>
                <input
                  type="number"
                  min={0}
                  value={icp.acv_min}
                  onChange={(e) =>
                    setIcp({ ...icp, acv_min: Number(e.target.value) })
                  }
                  placeholder="Min"
                  className="w-36 rounded-lg border border-[var(--border)] bg-white py-2 pl-7 pr-3 text-sm text-[var(--text-primary)] outline-none transition-colors focus:border-[var(--primary)] focus:ring-1 focus:ring-[var(--primary)]"
                />
              </div>
              <span className="text-sm text-[var(--text-muted)]">to</span>
              <div className="relative">
                <span className="absolute left-3 top-1/2 -translate-y-1/2 text-sm text-[var(--text-muted)]">
                  $
                </span>
                <input
                  type="number"
                  min={0}
                  value={icp.acv_max}
                  onChange={(e) =>
                    setIcp({ ...icp, acv_max: Number(e.target.value) })
                  }
                  placeholder="Max"
                  className="w-36 rounded-lg border border-[var(--border)] bg-white py-2 pl-7 pr-3 text-sm text-[var(--text-primary)] outline-none transition-colors focus:border-[var(--primary)] focus:ring-1 focus:ring-[var(--primary)]"
                />
              </div>
            </div>
          </div>

          {/* Target Geos */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Target Geographies
            </label>
            <TagInput
              tags={icp.target_geos}
              onTagsChange={(tags) => setIcp({ ...icp, target_geos: tags })}
              placeholder="Type a region and press Enter (e.g. US, Europe, APAC)"
            />
          </div>

          {/* Persona Keywords */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Persona Keywords
            </label>
            <TagInput
              tags={icp.persona_keywords}
              onTagsChange={(tags) =>
                setIcp({ ...icp, persona_keywords: tags })
              }
              placeholder="Type keywords and press Enter (e.g. VP Sales, CTO, Founder)"
            />
          </div>

          <button
            onClick={saveICP}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save ICP Settings
          </button>
        </div>
      </Section>

      {/* Scoring Thresholds */}
      <Section
        icon={SlidersHorizontal}
        title="Scoring Thresholds"
        description="Configure signal score thresholds that trigger engagement actions"
        iconColor="text-blue-600"
        iconBg="bg-blue-50"
      >
        <div className="space-y-6">
          <ThresholdSlider
            label="DM Threshold"
            value={scoring.dm_threshold}
            onChange={(v) => setScoring({ ...scoring, dm_threshold: v })}
            description="Signals scoring above this threshold will trigger a Direct Message engagement. Higher values mean only the highest-quality signals get a DM."
          />

          <ThresholdSlider
            label="Comment Threshold"
            value={scoring.comment_threshold}
            onChange={(v) => setScoring({ ...scoring, comment_threshold: v })}
            description="Signals scoring above this threshold will trigger a public comment reply. This is typically lower than the DM threshold since comments are less intrusive."
          />

          <div className="flex items-start gap-2 rounded-lg border border-blue-200 bg-blue-50 p-3">
            <Info size={14} className="mt-0.5 shrink-0 text-blue-500" />
            <p className="text-xs text-blue-700">
              Signals below the comment threshold will be logged but no automatic
              engagement action will be taken. Adjust these values based on your
              team&apos;s capacity and desired outreach volume.
            </p>
          </div>

          <button
            onClick={saveScoring}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save Scoring Settings
          </button>
        </div>
      </Section>

      {/* Engagement Mode */}
      <Section
        icon={Radio}
        title="Engagement Mode"
        description="Choose how Foresignal handles outreach for qualifying signals"
        iconColor="text-violet-600"
        iconBg="bg-violet-50"
      >
        <div className="space-y-4">
          {/* Mode A */}
          <label
            className={`flex cursor-pointer items-start gap-3 rounded-lg border p-4 transition-colors ${
              scoring.engagement_mode === "approval"
                ? "border-[var(--primary)] bg-[var(--primary)]/5"
                : "border-[var(--border)] hover:border-slate-300"
            }`}
          >
            <input
              type="radio"
              name="engagement_mode"
              value="approval"
              checked={scoring.engagement_mode === "approval"}
              onChange={() =>
                setScoring({ ...scoring, engagement_mode: "approval" })
              }
              className="mt-0.5 h-4 w-4 accent-[var(--primary)]"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-[var(--text-primary)]">
                  Mode A: Human Approval
                </span>
                <Shield size={14} className="text-emerald-500" />
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                AI generates outreach messages, but a human must review and approve
                before they are sent. Best for teams that want to maintain full
                control over all external communications.
              </p>
            </div>
          </label>

          {/* Mode B */}
          <label
            className={`flex cursor-pointer items-start gap-3 rounded-lg border p-4 transition-colors ${
              scoring.engagement_mode === "autonomous"
                ? "border-[var(--primary)] bg-[var(--primary)]/5"
                : "border-[var(--border)] hover:border-slate-300"
            } ${!isProPlan ? "opacity-60" : ""}`}
          >
            <input
              type="radio"
              name="engagement_mode"
              value="autonomous"
              checked={scoring.engagement_mode === "autonomous"}
              onChange={() => {
                if (isProPlan) {
                  setScoring({ ...scoring, engagement_mode: "autonomous" });
                } else {
                  toast.error("Autonomous mode requires Pro plan");
                }
              }}
              disabled={!isProPlan}
              className="mt-0.5 h-4 w-4 accent-[var(--primary)]"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm font-semibold text-[var(--text-primary)]">
                  Mode B: Autonomous
                </span>
                {!isProPlan && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-purple-100 px-2 py-0.5 text-[10px] font-semibold text-purple-700">
                    <Lock size={10} />
                    Pro plan required
                  </span>
                )}
              </div>
              <p className="mt-1 text-xs text-[var(--text-secondary)]">
                AI automatically sends outreach messages without human review.
                Uses the full LangGraph pipeline with guardrails and quality
                scoring. Only available on the Pro plan.
              </p>
            </div>
          </label>

          <button
            onClick={saveScoring}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save Engagement Mode
          </button>
        </div>
      </Section>

      {/* Reddit Configuration */}
      <Section
        icon={MessageSquare}
        title="Reddit Configuration"
        description="These settings control which Reddit communities and topics Foresignal monitors"
        iconColor="text-orange-600"
        iconBg="bg-orange-50"
      >
        <div className="space-y-5">
          {/* Subreddits */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Monitored Subreddits
            </label>
            <TagInput
              tags={icp.subreddits}
              onTagsChange={(tags) => setIcp({ ...icp, subreddits: tags })}
              placeholder="Type a subreddit name and press Enter (e.g. r/SaaS, r/startups)"
            />
            <p className="text-xs text-[var(--text-muted)]">
              Add the subreddits where your target audience is active
            </p>
          </div>

          {/* Keywords */}
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Monitoring Keywords
            </label>
            <TagInput
              tags={icp.keywords}
              onTagsChange={(tags) => setIcp({ ...icp, keywords: tags })}
              placeholder="Type a keyword and press Enter (e.g. CRM, sales automation)"
            />
            <p className="text-xs text-[var(--text-muted)]">
              Add keywords that indicate buying intent or relevant discussions
            </p>
          </div>

          <button
            onClick={saveICP}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save Reddit Settings
          </button>
        </div>
      </Section>

      {/* HackerNews Configuration */}
      <Section
        icon={Newspaper}
        title="HackerNews Configuration"
        description="Keywords used to filter Ask HN / Show HN / new stories during ingestion"
        iconColor="text-orange-600"
        iconBg="bg-orange-50"
      >
        <div className="space-y-5">
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              HackerNews Keywords
            </label>
            <TagInput
              tags={icp.hn_keywords}
              onTagsChange={(tags) => setIcp({ ...icp, hn_keywords: tags })}
              placeholder="Type a keyword and press Enter (e.g. CRM, sales tool, Ask HN)"
            />
            <p className="text-xs text-[var(--text-muted)]">
              Stories whose title or text contains any of these terms become signals.
              Leave blank to fall back to your Monitoring Keywords above.
            </p>
          </div>

          <button
            onClick={saveICP}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save HackerNews Settings
          </button>
        </div>
      </Section>

      {/* GitHub Configuration */}
      <Section
        icon={Github}
        title="GitHub Configuration"
        description="Repositories whose issues and discussions are scanned for buying intent"
        iconColor="text-slate-700"
        iconBg="bg-slate-100"
      >
        <div className="space-y-5">
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-[var(--text-primary)]">
              Monitored Repositories
            </label>
            <TagInput
              tags={icp.github_repos}
              onTagsChange={(tags) => setIcp({ ...icp, github_repos: tags })}
              placeholder="Type owner/repo and press Enter (e.g. twentyhq/twenty)"
            />
            <p className="text-xs text-[var(--text-muted)]">
              Use the <code>owner/repo</code> format. GitHub ingestion only runs when at
              least one repository is configured.
            </p>
          </div>

          <button
            onClick={saveICP}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save GitHub Settings
          </button>
        </div>
      </Section>

      {/* Notification Preferences */}
      <Section
        icon={Bell}
        title="Notification Preferences"
        description="Control what notifications you receive from Foresignal"
        iconColor="text-amber-600"
        iconBg="bg-amber-50"
      >
        <div className="space-y-5">
          <Toggle
            checked={notifications.high_score_alerts}
            onChange={(v) =>
              setNotifications({ ...notifications, high_score_alerts: v })
            }
            label="Email alerts for high-score signals"
            description="Get notified immediately when a signal scores above your DM threshold"
          />

          <div className="border-t border-[var(--border)]" />

          <Toggle
            checked={notifications.daily_digest}
            onChange={(v) =>
              setNotifications({ ...notifications, daily_digest: v })
            }
            label="Daily digest email"
            description="Receive a daily summary of new signals, engagements sent, and replies received"
          />

          <div className="border-t border-[var(--border)]" />

          <Toggle
            checked={notifications.weekly_summary}
            onChange={(v) =>
              setNotifications({ ...notifications, weekly_summary: v })
            }
            label="Weekly summary report"
            description="Get a comprehensive weekly report with analytics, engagement performance, and ROI metrics"
          />

          <button
            onClick={saveICP}
            disabled={updateMutation.isPending}
            className="inline-flex items-center gap-2 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            {updateMutation.isPending ? (
              <Loader2 size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            Save Notification Preferences
          </button>
        </div>
      </Section>

      {/* API Keys */}
      <Section
        icon={Key}
        title="API Keys"
        description="Manage API keys for programmatic access to your Foresignal data"
        iconColor="text-rose-600"
        iconBg="bg-rose-50"
      >
        {isProPlan ? (
          <div className="space-y-4">
            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-[var(--text-primary)]">
                API Key
              </label>
              <div className="flex items-center gap-2">
                <div className="flex flex-1 items-center rounded-lg border border-[var(--border)] bg-slate-50 px-3 py-2">
                  <code className="flex-1 font-mono text-sm text-[var(--text-primary)]">
                    {showApiKey ? apiKey : "\u2022".repeat(32)}
                  </code>
                  <button
                    type="button"
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="ml-2 rounded p-1 text-[var(--text-muted)] transition-colors hover:bg-slate-100 hover:text-[var(--text-primary)]"
                  >
                    {showApiKey ? <EyeOff size={14} /> : <Eye size={14} />}
                  </button>
                </div>
                <button
                  type="button"
                  onClick={copyApiKey}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border)] bg-white px-3 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-slate-50"
                >
                  <Copy size={14} />
                  Copy
                </button>
              </div>
            </div>

            <button
              type="button"
              onClick={() => toast.info("API key regeneration coming soon")}
              className="inline-flex items-center gap-2 rounded-lg border border-[var(--border)] bg-white px-4 py-2 text-sm font-medium text-[var(--text-primary)] transition-colors hover:bg-slate-50"
            >
              <RefreshCw size={14} />
              Generate New Key
            </button>

            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3">
              <Info size={14} className="mt-0.5 shrink-0 text-amber-600" />
              <p className="text-xs text-amber-700">
                Keep your API key secure. Do not share it publicly or commit it to
                version control. If compromised, regenerate immediately.
              </p>
            </div>
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center py-8 text-center">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-100">
              <Lock size={20} className="text-slate-400" />
            </div>
            <h3 className="mt-3 text-sm font-semibold text-[var(--text-primary)]">
              API access requires Pro plan
            </h3>
            <p className="mt-1 max-w-sm text-xs text-[var(--text-muted)]">
              Upgrade to the Pro plan to get API access for building custom
              integrations and automations with your Foresignal data.
            </p>
            <a
              href="/billing"
              className="mt-4 inline-flex items-center gap-1 rounded-lg bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-[var(--primary-dark)]"
            >
              View Plans
            </a>
          </div>
        )}
      </Section>

      {/* Danger Zone */}
      <div className="rounded-xl border border-red-200 bg-red-50/50 p-6 shadow-sm">
        <h2 className="text-base font-semibold text-[var(--danger)]">
          Danger Zone
        </h2>
        <p className="mt-1 text-sm text-[var(--text-muted)]">
          Irreversible actions for your account
        </p>
        <button className="mt-4 rounded-lg border border-red-300 bg-white px-4 py-2 text-sm font-medium text-[var(--danger)] transition-colors hover:bg-red-50">
          Delete account
        </button>
      </div>
    </div>
  );
}
