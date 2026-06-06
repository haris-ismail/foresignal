import { useCallback, useMemo, useState } from "react";
import { BarChart3, BrainCircuit, CheckCircle2, Download, Target } from "lucide-react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
  Cell,
} from "recharts";
import FunnelChart from "@/components/analytics/FunnelChart";
import {
  useFunnel,
  useModelPerformance,
  useRevenueByType,
  useScoreDistribution,
  usePlatformBreakdown,
} from "@/hooks/useAnalytics";
import type {
  FunnelStage,
  RevenueByType,
  ScoreDistribution,
  PlatformBreakdown,
} from "@/types";

const DAY_OPTIONS = [7, 30, 90] as const;

const PLATFORM_COLORS: Record<string, string> = {
  reddit: "#FF4500",
  linkedin: "#0A66C2",
};

const SCORE_BAR_COLORS = [
  "#EF4444", "#F97316", "#F59E0B", "#EAB308",
  "#84CC16", "#22C55E", "#10B981", "#14B8A6",
  "#06B6D4", "#3B82F6",
];

// ── Score Distribution Tooltip ──────────────────────────────

interface ScoreTooltipProps {
  active?: boolean;
  payload?: Array<{ payload: ScoreDistribution; value: number }>;
}

function ScoreTooltip({ active, payload }: ScoreTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  const item = payload[0]?.payload;
  if (!item) return null;
  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2 shadow-lg">
      <p className="text-sm font-semibold text-[var(--text-primary)]">
        Score: {item.bucket}
      </p>
      <p className="text-xs text-slate-500">
        Count: {item.count.toLocaleString()}
      </p>
    </div>
  );
}

// ── CSV Export Utility ───────────────────────────────────────

function exportToCSV(
  funnel: FunnelStage[],
  revenueByType: RevenueByType[],
  scoreDist: ScoreDistribution[],
  platforms: PlatformBreakdown[]
) {
  const lines: string[] = [];

  // Funnel
  lines.push("--- Signal-to-Revenue Funnel ---");
  lines.push("Stage,Count,Conversion Rate (%)");
  funnel.forEach((s) =>
    lines.push(`${s.stage},${s.count},${s.conversion_rate}`)
  );

  lines.push("");

  // Revenue by type
  lines.push("--- Revenue by Signal Type ---");
  lines.push("Intent Class,Signals,Revenue,Avg Deal Size");
  revenueByType.forEach((r) =>
    lines.push(
      `${r.intent_class},${r.signals},${r.revenue.toFixed(2)},${r.avg_deal_size.toFixed(2)}`
    )
  );

  lines.push("");

  // Score distribution
  lines.push("--- Score Distribution ---");
  lines.push("Bucket,Count");
  scoreDist.forEach((s) => lines.push(`${s.bucket},${s.count}`));

  lines.push("");

  // Platforms
  lines.push("--- Platform Breakdown ---");
  lines.push("Platform,Signals,Engagements,Meetings,Revenue");
  platforms.forEach((p) =>
    lines.push(
      `${p.platform},${p.signals},${p.engagements},${p.meetings},${p.revenue.toFixed(2)}`
    )
  );

  const blob = new Blob([lines.join("\n")], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `foresignal-analytics-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

// ── Section skeleton ────────────────────────────────────────

function SectionSkeleton({ height = "h-64" }: { height?: string }) {
  return (
    <div
      className={`${height} animate-pulse rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm`}
    />
  );
}

// ── Main Page ───────────────────────────────────────────────

export default function AnalyticsPage() {
  const [days, setDays] = useState<number>(30);

  const { data: funnel, isLoading: funnelLoading } = useFunnel(days);
  const { data: revenueByType, isLoading: revenueLoading } =
    useRevenueByType(days);
  const { data: scoreDist, isLoading: scoreLoading } = useScoreDistribution();
  const { data: platforms, isLoading: platformsLoading } =
    usePlatformBreakdown(days);
  const { data: modelPerf, isLoading: modelPerfLoading } =
    useModelPerformance();

  const handleExport = useCallback(() => {
    exportToCSV(
      funnel ?? [],
      revenueByType ?? [],
      scoreDist ?? [],
      platforms ?? []
    );
  }, [funnel, revenueByType, scoreDist, platforms]);

  // Revenue totals for the table
  const revenueTotals = useMemo(() => {
    if (!revenueByType) return { signals: 0, revenue: 0 };
    return revenueByType.reduce(
      (acc, r) => ({
        signals: acc.signals + r.signals,
        revenue: acc.revenue + r.revenue,
      }),
      { signals: 0, revenue: 0 }
    );
  }, [revenueByType]);

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-violet-500/10">
            <BarChart3 size={20} className="text-violet-500" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
              Analytics
            </h1>
            <p className="text-sm text-[var(--text-secondary)]">
              Deep insights into your sales intelligence performance
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {/* Date range picker */}
          <div className="flex rounded-lg border border-[var(--border)] bg-[var(--card)] p-0.5">
            {DAY_OPTIONS.map((d) => (
              <button
                key={d}
                onClick={() => setDays(d)}
                className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
                  days === d
                    ? "bg-[var(--primary)] text-white shadow-sm"
                    : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {d}d
              </button>
            ))}
          </div>

          {/* Export */}
          <button
            onClick={handleExport}
            className="flex items-center gap-2 rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-1.5 text-sm font-medium text-[var(--text-secondary)] shadow-sm transition-colors hover:bg-slate-50 hover:text-[var(--text-primary)]"
          >
            <Download size={15} />
            Export CSV
          </button>
        </div>
      </div>

      {/* Funnel */}
      <FunnelChart data={funnel ?? []} loading={funnelLoading} />

      {/* Revenue by Signal Type */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="border-b border-[var(--border)] px-6 py-4">
          <h3 className="text-base font-semibold text-[var(--text-primary)]">
            Revenue by Signal Type
          </h3>
          <p className="text-sm text-slate-500">
            Intent classification vs revenue attribution
          </p>
        </div>
        {revenueLoading ? (
          <div className="p-6">
            <SectionSkeleton height="h-48" />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-xs uppercase tracking-wider text-slate-500">
                  <th className="px-6 py-3 font-medium">Intent Class</th>
                  <th className="px-6 py-3 font-medium text-right">Signals</th>
                  <th className="px-6 py-3 font-medium text-right">Revenue</th>
                  <th className="px-6 py-3 font-medium text-right">
                    Avg Deal Size
                  </th>
                </tr>
              </thead>
              <tbody>
                {(revenueByType ?? []).length === 0 ? (
                  <tr>
                    <td
                      colSpan={4}
                      className="px-6 py-8 text-center text-slate-400"
                    >
                      No revenue data for this period
                    </td>
                  </tr>
                ) : (
                  <>
                    {(revenueByType ?? []).map((row) => (
                      <tr
                        key={row.intent_class}
                        className="border-b border-[var(--border)] last:border-b-0 hover:bg-slate-50/50"
                      >
                        <td className="px-6 py-3 font-medium capitalize text-[var(--text-primary)]">
                          {row.intent_class}
                        </td>
                        <td className="px-6 py-3 text-right text-[var(--text-secondary)]">
                          {row.signals.toLocaleString()}
                        </td>
                        <td className="px-6 py-3 text-right font-medium text-emerald-600">
                          ${row.revenue.toLocaleString("en-US", { minimumFractionDigits: 2 })}
                        </td>
                        <td className="px-6 py-3 text-right text-[var(--text-secondary)]">
                          ${row.avg_deal_size.toLocaleString("en-US", { minimumFractionDigits: 2 })}
                        </td>
                      </tr>
                    ))}
                    {/* Totals row */}
                    <tr className="border-t-2 border-[var(--border)] bg-slate-50/50 font-semibold">
                      <td className="px-6 py-3 text-[var(--text-primary)]">
                        Total
                      </td>
                      <td className="px-6 py-3 text-right text-[var(--text-primary)]">
                        {revenueTotals.signals.toLocaleString()}
                      </td>
                      <td className="px-6 py-3 text-right text-emerald-600">
                        ${revenueTotals.revenue.toLocaleString("en-US", { minimumFractionDigits: 2 })}
                      </td>
                      <td className="px-6 py-3 text-right text-[var(--text-secondary)]">
                        --
                      </td>
                    </tr>
                  </>
                )}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Score Distribution + Platform Breakdown side by side */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Score Distribution Histogram */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
          <div className="border-b border-[var(--border)] px-6 py-4">
            <h3 className="text-base font-semibold text-[var(--text-primary)]">
              Score Distribution
            </h3>
            <p className="text-sm text-slate-500">
              Composite score histogram across all signals
            </p>
          </div>
          {scoreLoading ? (
            <div className="p-6">
              <SectionSkeleton height="h-52" />
            </div>
          ) : (
            <div className="p-4">
              <ResponsiveContainer width="100%" height={260}>
                <BarChart
                  data={scoreDist ?? []}
                  margin={{ top: 10, right: 10, left: 0, bottom: 10 }}
                >
                  <CartesianGrid
                    strokeDasharray="3 3"
                    stroke="var(--border)"
                    vertical={false}
                  />
                  <XAxis
                    dataKey="bucket"
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
                    axisLine={false}
                    tickLine={false}
                    width={40}
                  />
                  <Tooltip content={<ScoreTooltip />} cursor={false} />
                  <Bar dataKey="count" radius={[4, 4, 0, 0]} barSize={28}>
                    {(scoreDist ?? []).map((_, index) => (
                      <Cell
                        key={`cell-${index}`}
                        fill={SCORE_BAR_COLORS[index % SCORE_BAR_COLORS.length]}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        {/* Platform Breakdown Detailed Table */}
        <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
          <div className="border-b border-[var(--border)] px-6 py-4">
            <h3 className="text-base font-semibold text-[var(--text-primary)]">
              Platform Breakdown
            </h3>
            <p className="text-sm text-slate-500">
              Detailed performance by source platform
            </p>
          </div>
          {platformsLoading ? (
            <div className="p-6">
              <SectionSkeleton height="h-48" />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-[var(--border)] text-xs uppercase tracking-wider text-slate-500">
                    <th className="px-6 py-3 font-medium">Platform</th>
                    <th className="px-6 py-3 font-medium text-right">
                      Signals
                    </th>
                    <th className="px-6 py-3 font-medium text-right">
                      Engagements
                    </th>
                    <th className="px-6 py-3 font-medium text-right">
                      Meetings
                    </th>
                    <th className="px-6 py-3 font-medium text-right">
                      Revenue
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {(platforms ?? []).length === 0 ? (
                    <tr>
                      <td
                        colSpan={5}
                        className="px-6 py-8 text-center text-slate-400"
                      >
                        No platform data for this period
                      </td>
                    </tr>
                  ) : (
                    (platforms ?? []).map((p) => (
                      <tr
                        key={p.platform}
                        className="border-b border-[var(--border)] last:border-b-0 hover:bg-slate-50/50"
                      >
                        <td className="px-6 py-3">
                          <span className="inline-flex items-center gap-2 font-medium capitalize text-[var(--text-primary)]">
                            <span
                              className="inline-block h-2.5 w-2.5 rounded-full"
                              style={{
                                backgroundColor:
                                  PLATFORM_COLORS[p.platform.toLowerCase()] ??
                                  "#94A3B8",
                              }}
                            />
                            {p.platform}
                          </span>
                        </td>
                        <td className="px-6 py-3 text-right text-[var(--text-secondary)]">
                          {p.signals.toLocaleString()}
                        </td>
                        <td className="px-6 py-3 text-right text-[var(--text-secondary)]">
                          {p.engagements.toLocaleString()}
                        </td>
                        <td className="px-6 py-3 text-right text-[var(--text-secondary)]">
                          {p.meetings.toLocaleString()}
                        </td>
                        <td className="px-6 py-3 text-right font-medium text-emerald-600">
                          $
                          {p.revenue.toLocaleString("en-US", {
                            minimumFractionDigits: 2,
                          })}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Model Performance (Learning Agent) */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="border-b border-[var(--border)] px-6 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/10">
              <BrainCircuit size={16} className="text-indigo-500" />
            </div>
            <div>
              <h3 className="text-base font-semibold text-[var(--text-primary)]">
                Model Performance
              </h3>
              <p className="text-sm text-slate-500">
                Learning agent feedback loop accuracy metrics
              </p>
            </div>
          </div>
        </div>
        {modelPerfLoading ? (
          <div className="p-6">
            <SectionSkeleton height="h-40" />
          </div>
        ) : (
          <div className="p-6">
            {/* Metric cards row */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              {/* Scoring Accuracy */}
              <div className="rounded-lg border border-[var(--border)] bg-slate-50/50 p-4">
                <div className="flex items-center gap-2 text-sm text-slate-500">
                  <Target size={14} />
                  Scoring Accuracy
                </div>
                <p className="mt-1 text-2xl font-bold text-[var(--text-primary)]">
                  {modelPerf?.meeting_accuracy?.toFixed(1) ?? "0.0"}%
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  P0 signals (score &gt;= 70) that led to meetings
                </p>
              </div>

              {/* Revenue Accuracy */}
              <div className="rounded-lg border border-[var(--border)] bg-slate-50/50 p-4">
                <div className="flex items-center gap-2 text-sm text-slate-500">
                  <CheckCircle2 size={14} />
                  Revenue Accuracy
                </div>
                <p className="mt-1 text-2xl font-bold text-[var(--text-primary)]">
                  {modelPerf?.revenue_accuracy?.toFixed(1) ?? "0.0"}%
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  High-scored signals that became closed-won
                </p>
              </div>

              {/* Total Outcomes */}
              <div className="rounded-lg border border-[var(--border)] bg-slate-50/50 p-4">
                <div className="flex items-center gap-2 text-sm text-slate-500">
                  <BarChart3 size={14} />
                  Total Outcomes
                </div>
                <p className="mt-1 text-2xl font-bold text-[var(--text-primary)]">
                  {modelPerf?.total_outcomes?.toLocaleString() ?? "0"}
                </p>
                <p className="mt-0.5 text-xs text-slate-400">
                  Closed outcomes tracked across all signals
                </p>
              </div>

              {/* Learning Loop Status */}
              <div className="rounded-lg border border-[var(--border)] bg-slate-50/50 p-4">
                <div className="flex items-center gap-2 text-sm text-slate-500">
                  <BrainCircuit size={14} />
                  Learning Loop
                </div>
                <div className="mt-1">
                  {modelPerf?.learning_active ? (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-100 px-2.5 py-1 text-sm font-semibold text-emerald-700">
                      <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
                      Active
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-sm font-semibold text-slate-500">
                      <span className="inline-block h-2 w-2 rounded-full bg-slate-400" />
                      Inactive
                    </span>
                  )}
                </div>
                <p className="mt-1.5 text-xs text-slate-400">
                  {modelPerf?.learning_active
                    ? "Weights are being auto-tuned based on outcomes"
                    : `Needs at least 5 closed outcomes. You have ${modelPerf?.total_outcomes ?? 0}.`}
                </p>
              </div>
            </div>

            {/* Activation message */}
            {!modelPerf?.learning_active && (
              <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
                The learning engine needs at least 5 closed outcomes to activate.
                You have {modelPerf?.total_outcomes ?? 0}. Record more deal
                outcomes to start automatic scoring weight optimization.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
