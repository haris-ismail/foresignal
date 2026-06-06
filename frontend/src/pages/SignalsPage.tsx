import { useState, useCallback } from "react";
import {
  Activity,
  ChevronLeft,
  ChevronRight,
  Filter,
  Plus,
  Search,
  TrendingUp,
  X,
  Zap,
} from "lucide-react";
import { toast } from "sonner";
import { SignalFeed } from "@/components/signals/SignalFeed";
import { SignalDetail } from "@/components/signals/SignalDetail";
import {
  useSignals,
  useSignal,
  useSignalStats,
  useIgnoreSignal,
  useTriggerIngestion,
} from "@/hooks/useSignals";
import type { SignalListParams } from "@/api/signals";

// ── Ingestion Modal ──────────────────────────────────────────

function IngestionModal({ onClose }: { onClose: () => void }) {
  const [sources, setSources] = useState<Record<"hackernews" | "github" | "reddit", boolean>>({
    hackernews: true,
    github: true,
    reddit: false,
  });
  const [subreddits, setSubreddits] = useState("");
  const [keywords, setKeywords] = useState("");
  const [githubRepos, setGithubRepos] = useState("");
  const [limit, setLimit] = useState(20);
  const triggerMutation = useTriggerIngestion();

  const toggleSource = (key: "hackernews" | "github" | "reddit") =>
    setSources((s) => ({ ...s, [key]: !s[key] }));

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const activeSources = (Object.keys(sources) as Array<keyof typeof sources>).filter(
      (k) => sources[k],
    );
    if (activeSources.length === 0) {
      toast.error("Pick at least one source");
      return;
    }
    const subs = subreddits.split(",").map((s) => s.trim()).filter(Boolean);
    const kws = keywords.split(",").map((k) => k.trim()).filter(Boolean);
    const repos = githubRepos.split(",").map((r) => r.trim()).filter(Boolean);

    if (sources.reddit && (subs.length === 0 || kws.length === 0)) {
      toast.error("Reddit source needs at least one subreddit + keyword");
      return;
    }

    triggerMutation.mutate(
      {
        platform: activeSources[0], // legacy field, ignored by backend now
        sources: activeSources,
        subreddits: subs.length ? subs : undefined,
        keywords: kws.length ? kws : undefined,
        github_repos: repos.length ? repos : undefined,
        limit,
      },
      { onSuccess: () => onClose() }
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      <div className="absolute inset-0 bg-black/40" onClick={onClose} />
      <div className="relative z-10 w-full max-w-md rounded-xl bg-[var(--card)] p-6 shadow-xl">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">
            Trigger Ingestion
          </h2>
          <button onClick={onClose} className="rounded-lg p-1.5 text-[var(--text-muted)] hover:bg-[var(--bg)]">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label className="mb-1.5 block text-sm font-medium text-[var(--text-secondary)]">Sources</label>
            <div className="flex flex-wrap gap-2">
              {(["hackernews", "github", "reddit"] as const).map((key) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => toggleSource(key)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-semibold capitalize ${
                    sources[key]
                      ? "border-emerald-500 bg-emerald-500/10 text-emerald-600"
                      : "border-[var(--border)] text-[var(--text-muted)]"
                  }`}
                >
                  {key === "hackernews" ? "HackerNews" : key === "github" ? "GitHub" : "Reddit"}
                </button>
              ))}
            </div>
            <p className="mt-1 text-xs text-[var(--text-muted)]">
              Defaults to your org's ICP keywords when these fields are blank.
            </p>
          </div>

          {sources.reddit && (
            <>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-[var(--text-secondary)]">
                  Subreddits (comma-separated)
                </label>
                <input
                  type="text"
                  value={subreddits}
                  onChange={(e) => setSubreddits(e.target.value)}
                  placeholder="sales, SaaS, B2BSales"
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
                />
              </div>
              <div>
                <label className="mb-1.5 block text-sm font-medium text-[var(--text-secondary)]">
                  Reddit keywords (comma-separated)
                </label>
                <input
                  type="text"
                  value={keywords}
                  onChange={(e) => setKeywords(e.target.value)}
                  placeholder="looking for CRM, need sales tool"
                  className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
                />
              </div>
            </>
          )}

          {sources.github && (
            <div>
              <label className="mb-1.5 block text-sm font-medium text-[var(--text-secondary)]">
                GitHub repos (owner/name, comma-separated)
              </label>
              <input
                type="text"
                value={githubRepos}
                onChange={(e) => setGithubRepos(e.target.value)}
                placeholder="twentyhq/twenty, mautic/mautic"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)]"
              />
              <p className="mt-1 text-xs text-[var(--text-muted)]">
                Leave blank to use icp_config.github_repos defaults.
              </p>
            </div>
          )}

          <div>
            <label className="mb-1.5 block text-sm font-medium text-[var(--text-secondary)]">
              Limit per source
            </label>
            <input
              type="number"
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              min={1}
              max={500}
              className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)]"
            />
          </div>

          <button
            type="submit"
            disabled={triggerMutation.isPending}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700 disabled:opacity-50"
          >
            {triggerMutation.isPending ? (
              <div className="h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent" />
            ) : (
              <Zap size={16} />
            )}
            {triggerMutation.isPending ? "Dispatching..." : "Start Ingestion"}
          </button>
        </form>
      </div>
    </div>
  );
}

// ── Stats Cards ──────────────────────────────────────────────

function StatsCards() {
  const { data: stats, isLoading } = useSignalStats();

  if (isLoading || !stats) {
    return (
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {Array.from({ length: 4 }).map((_, i) => (
          <div
            key={i}
            className="animate-pulse rounded-xl border border-[var(--border)] bg-[var(--card)] p-4"
          >
            <div className="h-4 w-20 rounded bg-[var(--border)]" />
            <div className="mt-2 h-8 w-16 rounded bg-[var(--border)]" />
          </div>
        ))}
      </div>
    );
  }

  const newCount = stats.by_status.new || 0;
  const scoredCount = stats.by_status.scored || 0;
  // Top platform by signal count (shows whichever source is dominant).
  const platformEntries = Object.entries(stats.by_platform || {}) as Array<[string, number]>;
  const sortedPlatforms = platformEntries
    .filter(([, count]) => count > 0)
    .sort((a, b) => b[1] - a[1]);
  const topPlatformLabel =
    sortedPlatforms.length > 0
      ? sortedPlatforms
          .slice(0, 3)
          .map(([name, count]) => `${name === "hackernews" ? "HN" : name} ${count}`)
          .join(" · ")
      : "—";

  const cards = [
    {
      label: "Total Signals",
      value: stats.total,
      icon: Activity,
      color: "text-blue-600",
      bg: "bg-blue-500/10",
    },
    {
      label: "New",
      value: newCount,
      icon: Zap,
      color: "text-amber-600",
      bg: "bg-amber-500/10",
    },
    {
      label: "Scored",
      value: scoredCount,
      icon: TrendingUp,
      color: "text-emerald-600",
      bg: "bg-emerald-500/10",
    },
    {
      label: "Top platforms",
      value: topPlatformLabel,
      icon: Filter,
      color: "text-violet-600",
      bg: "bg-violet-500/10",
    },
  ];

  return (
    <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
      {cards.map((card) => (
        <div
          key={card.label}
          className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-4"
        >
          <div className="flex items-center gap-2">
            <div
              className={`flex h-8 w-8 items-center justify-center rounded-lg ${card.bg}`}
            >
              <card.icon size={16} className={card.color} />
            </div>
            <span className="text-xs font-medium text-[var(--text-muted)]">
              {card.label}
            </span>
          </div>
          <p className="mt-2 text-2xl font-bold text-[var(--text-primary)]">
            {card.value}
          </p>
        </div>
      ))}
    </div>
  );
}

// ── Filter Bar ───────────────────────────────────────────────

interface FilterBarProps {
  filters: SignalListParams;
  onFilterChange: (filters: SignalListParams) => void;
}

function FilterBar({ filters, onFilterChange }: FilterBarProps) {
  const [searchInput, setSearchInput] = useState(filters.search || "");

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    onFilterChange({ ...filters, search: searchInput || undefined, page: 1 });
  };

  return (
    <div className="flex flex-wrap items-center gap-3">
      {/* Search */}
      <form onSubmit={handleSearch} className="relative flex-1 min-w-[200px]">
        <Search
          size={16}
          className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--text-muted)]"
        />
        <input
          type="text"
          value={searchInput}
          onChange={(e) => setSearchInput(e.target.value)}
          placeholder="Search signals..."
          className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] py-2 pl-9 pr-3 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
        />
      </form>

      {/* Platform */}
      <select
        value={filters.platform || ""}
        onChange={(e) =>
          onFilterChange({
            ...filters,
            platform: e.target.value || undefined,
            page: 1,
          })
        }
        className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      >
        <option value="">All Platforms</option>
        <option value="hackernews">HackerNews</option>
        <option value="github">GitHub</option>
        <option value="reddit">Reddit</option>
        <option value="linkedin">LinkedIn</option>
      </select>

      {/* Status */}
      <select
        value={filters.status || ""}
        onChange={(e) =>
          onFilterChange({
            ...filters,
            status: e.target.value || undefined,
            page: 1,
          })
        }
        className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      >
        <option value="">All Statuses</option>
        <option value="new">New</option>
        <option value="scored">Scored</option>
        <option value="queued">Queued</option>
        <option value="executed">Executed</option>
        <option value="ignored">Ignored</option>
      </select>

      {/* Score Tier */}
      <select
        value={
          filters.min_score !== undefined
            ? filters.min_score >= 70
              ? "high"
              : filters.min_score >= 40
                ? "medium"
                : "low"
            : ""
        }
        onChange={(e) => {
          const val = e.target.value;
          let min: number | undefined;
          let max: number | undefined;
          if (val === "high") {
            min = 70;
            max = 100;
          } else if (val === "medium") {
            min = 40;
            max = 69;
          } else if (val === "low") {
            min = 0;
            max = 39;
          }
          onFilterChange({
            ...filters,
            min_score: min,
            max_score: max,
            page: 1,
          });
        }}
        className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      >
        <option value="">All Scores</option>
        <option value="high">High (70+)</option>
        <option value="medium">Medium (40-69)</option>
        <option value="low">Low (&lt;40)</option>
      </select>

      {/* Date range - from */}
      <input
        type="date"
        value={filters.date_from || ""}
        onChange={(e) =>
          onFilterChange({
            ...filters,
            date_from: e.target.value || undefined,
            page: 1,
          })
        }
        className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      />

      {/* Date range - to */}
      <input
        type="date"
        value={filters.date_to || ""}
        onChange={(e) =>
          onFilterChange({
            ...filters,
            date_to: e.target.value || undefined,
            page: 1,
          })
        }
        className="rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text-primary)] focus:border-emerald-500 focus:outline-none focus:ring-1 focus:ring-emerald-500"
      />
    </div>
  );
}

// ── Pagination ───────────────────────────────────────────────

interface PaginationProps {
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
}

function Pagination({ page, totalPages, onPageChange }: PaginationProps) {
  if (totalPages <= 1) return null;

  return (
    <div className="flex items-center justify-between pt-4">
      <p className="text-sm text-[var(--text-muted)]">
        Page {page} of {totalPages}
      </p>
      <div className="flex items-center gap-2">
        <button
          onClick={() => onPageChange(page - 1)}
          disabled={page <= 1}
          className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-sm text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)] disabled:cursor-not-allowed disabled:opacity-40"
        >
          <ChevronLeft size={16} />
          Previous
        </button>
        <button
          onClick={() => onPageChange(page + 1)}
          disabled={page >= totalPages}
          className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-sm text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)] disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}

// ── Main Page ────────────────────────────────────────────────

export default function SignalsPage() {
  const [filters, setFilters] = useState<SignalListParams>({
    page: 1,
    page_size: 20,
  });
  const [selectedSignalId, setSelectedSignalId] = useState<string | null>(null);
  const [showIngestionModal, setShowIngestionModal] = useState(false);

  const { data, isLoading } = useSignals(filters);
  const { data: selectedSignal, isLoading: signalLoading } = useSignal(
    selectedSignalId || ""
  );
  const ignoreMutation = useIgnoreSignal();

  const handleFilterChange = useCallback((newFilters: SignalListParams) => {
    setFilters(newFilters);
  }, []);

  const handleViewDetail = useCallback((signalId: string) => {
    setSelectedSignalId(signalId);
  }, []);

  const handleIgnore = useCallback(
    (signalId: string) => {
      ignoreMutation.mutate(signalId);
    },
    [ignoreMutation]
  );

  const handleCloseDetail = useCallback(() => {
    setSelectedSignalId(null);
  }, []);

  const handlePageChange = useCallback(
    (page: number) => {
      setFilters((prev) => ({ ...prev, page }));
    },
    []
  );

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-amber-500/10">
            <Activity size={20} className="text-amber-500" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
              Signals
            </h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Track and manage buying signals across all channels
            </p>
          </div>
        </div>
        <button
          onClick={() => setShowIngestionModal(true)}
          className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
        >
          <Plus size={16} />
          Trigger Ingestion
        </button>
      </div>

      {/* Stats */}
      <StatsCards />

      {/* Filters */}
      <FilterBar filters={filters} onFilterChange={handleFilterChange} />

      {/* Signal feed */}
      <SignalFeed
        signals={data?.items || []}
        loading={isLoading}
        onViewDetail={handleViewDetail}
        onIgnore={handleIgnore}
      />

      {/* Pagination */}
      {data && (
        <Pagination
          page={data.page}
          totalPages={data.total_pages}
          onPageChange={handlePageChange}
        />
      )}

      {/* Signal detail drawer */}
      {selectedSignalId && (
        <SignalDetail
          signal={selectedSignal || null}
          loading={signalLoading}
          onClose={handleCloseDetail}
        />
      )}

      {/* Ingestion modal */}
      {showIngestionModal && (
        <IngestionModal onClose={() => setShowIngestionModal(false)} />
      )}
    </div>
  );
}
