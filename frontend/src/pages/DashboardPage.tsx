import { useMemo } from "react";
import {
  LayoutDashboard,
  Activity,
  Inbox,
  MessageSquare,
  DollarSign,
  Flame,
  ShieldAlert,
  Target,
} from "lucide-react";
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Tooltip,
  Legend,
} from "recharts";
import KPICard from "@/components/analytics/KPICard";
import FunnelChart from "@/components/analytics/FunnelChart";
import RevenueChart from "@/components/analytics/RevenueChart";
import {
  useDashboardMetrics,
  useFunnel,
  usePlatformBreakdown,
} from "@/hooks/useAnalytics";
import { useIntelligenceOverview } from "@/hooks/useIntelligence";
import type { PlatformBreakdown } from "@/types";

const PLATFORM_COLORS: Record<string, string> = {
  reddit: "#FF4500",
  linkedin: "#0A66C2",
};

const DEFAULT_COLORS = ["#3B82F6", "#8B5CF6", "#F59E0B", "#10B981", "#EF4444"];

function getPlatformColor(platform: string, index: number): string {
  return (
    PLATFORM_COLORS[platform.toLowerCase()] ||
    DEFAULT_COLORS[index % DEFAULT_COLORS.length] ||
    "#3B82F6"
  );
}

interface PlatformTooltipProps {
  active?: boolean;
  payload?: Array<{
    payload: PlatformBreakdown & { color: string };
    value: number;
    name: string;
  }>;
}

function PlatformTooltip({ active, payload }: PlatformTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  const item = payload[0]?.payload;
  if (!item) return null;

  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2 shadow-lg">
      <p className="text-sm font-semibold capitalize text-[var(--text-primary)]">
        {item.platform}
      </p>
      <p className="text-xs text-slate-500">
        Signals: {item.signals.toLocaleString()}
      </p>
      <p className="text-xs text-slate-500">
        Engagements: {item.engagements.toLocaleString()}
      </p>
    </div>
  );
}

function ChartSkeleton({ label }: { label: string }) {
  return (
    <div className="flex h-72 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm animate-pulse">
      <p className="text-sm text-slate-400">{label}</p>
    </div>
  );
}

export default function DashboardPage() {
  const { data: metrics, isLoading: metricsLoading } = useDashboardMetrics();
  const { data: funnel, isLoading: funnelLoading } = useFunnel(30);
  const { data: platforms, isLoading: platformsLoading } =
    usePlatformBreakdown(30);
  const { data: intelligence } = useIntelligenceOverview();

  // Generate mock signal volume data from metrics for the line chart
  const signalVolumeData = useMemo(() => {
    const totalWeek = metrics?.total_signals_week ?? 0;
    const dailyAvg = totalWeek > 0 ? Math.round(totalWeek / 7) : 0;
    const now = new Date();
    return Array.from({ length: 30 }, (_, i) => {
      const date = new Date(now);
      date.setDate(date.getDate() - (29 - i));
      const variation = Math.max(0, dailyAvg + Math.round((Math.random() - 0.5) * dailyAvg * 0.6));
      return {
        date: date.toISOString().slice(0, 10),
        revenue: variation,
      };
    });
  }, [metrics?.total_signals_week]);

  // Donut chart data
  const donutData = useMemo(() => {
    if (!platforms || platforms.length === 0) return [];
    return platforms.map((p, i) => ({
      ...p,
      name: p.platform.charAt(0).toUpperCase() + p.platform.slice(1),
      value: p.signals,
      color: getPlatformColor(p.platform, i),
    }));
  }, [platforms]);

  return (
    <div className="space-y-6">
      {/* Page header */}
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[var(--primary)]/10">
          <LayoutDashboard size={20} className="text-[var(--primary)]" />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Dashboard
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Overview of your sales intelligence
          </p>
        </div>
      </div>

      {/* TOP ROW: 4 KPI cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KPICard
          title="Signals Today"
          value={metrics?.total_signals_today ?? 0}
          icon={Activity}
          iconColor="text-blue-600"
          iconBgColor="bg-blue-50"
          format="number"
          loading={metricsLoading}
        />
        <KPICard
          title="Pending Approvals"
          value={metrics?.pending_approvals_count ?? 0}
          icon={Inbox}
          iconColor="text-amber-600"
          iconBgColor="bg-amber-50"
          format="number"
          loading={metricsLoading}
        />
        <KPICard
          title="Reply Rate"
          value={metrics?.reply_rate ?? 0}
          icon={MessageSquare}
          iconColor="text-emerald-600"
          iconBgColor="bg-emerald-50"
          format="percentage"
          loading={metricsLoading}
        />
        <KPICard
          title="Pipeline Influenced"
          value={metrics?.pipeline_influenced ?? 0}
          icon={DollarSign}
          iconColor="text-violet-600"
          iconBgColor="bg-violet-50"
          format="currency"
          loading={metricsLoading}
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <div className="ember-card p-5">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-[var(--text-primary)]">Pre-Visit Intent</h3>
            <Flame size={18} className="text-[var(--primary)]" />
          </div>
          <p className="font-mono-num mt-3 text-3xl font-semibold text-[var(--text-primary)]">
            {intelligence?.summary.pre_visit_count ?? 0}
          </p>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Prospects detected before website activity.
          </p>
        </div>
        <div className="ember-card p-5">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-[var(--text-primary)]">Counter-Signals</h3>
            <ShieldAlert size={18} className="text-[var(--danger)]" />
          </div>
          <p className="font-mono-num mt-3 text-3xl font-semibold text-[var(--text-primary)]">
            {intelligence?.summary.counter_signal_count ?? 0}
          </p>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Outreach suppression moments that protect sender reputation.
          </p>
        </div>
        <div className="ember-card p-5">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold text-[var(--text-primary)]">Hijack Openings</h3>
            <Target size={18} className="text-[var(--accent)]" />
          </div>
          <p className="font-mono-num mt-3 text-3xl font-semibold text-[var(--text-primary)]">
            {intelligence?.summary.hijack_opportunity_count ?? 0}
          </p>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Competitor complaints and alternative requests with receipts.
          </p>
        </div>
      </div>

      {/* MIDDLE ROW: Signal-to-Revenue Funnel */}
      <FunnelChart data={funnel ?? []} loading={funnelLoading} />

      {/* BOTTOM ROW: 2 columns */}
      <div className="grid gap-4 lg:grid-cols-2">
        {/* LEFT: Signal Volume line chart */}
        {metricsLoading ? (
          <ChartSkeleton label="Loading signal volume..." />
        ) : (
          <RevenueChart
            data={signalVolumeData}
            title="Signal Volume"
            color="#6366F1"
            valuePrefix=""
            dataKey="revenue"
          />
        )}

        {/* RIGHT: Platform Breakdown donut chart */}
        {platformsLoading ? (
          <ChartSkeleton label="Loading platform breakdown..." />
        ) : (
          <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
            <div className="border-b border-[var(--border)] px-6 py-4">
              <h3 className="text-base font-semibold text-[var(--text-primary)]">
                Platform Breakdown
              </h3>
              <p className="text-sm text-slate-500">Signals by source platform</p>
            </div>
            <div className="p-4">
              {donutData.length === 0 ? (
                <div className="flex h-[240px] items-center justify-center">
                  <p className="text-sm text-slate-400">No platform data available</p>
                </div>
              ) : (
                <ResponsiveContainer width="100%" height={240}>
                  <PieChart>
                    <Pie
                      data={donutData}
                      cx="50%"
                      cy="50%"
                      innerRadius={60}
                      outerRadius={90}
                      paddingAngle={3}
                      dataKey="value"
                      nameKey="name"
                    >
                      {donutData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip content={<PlatformTooltip />} />
                    <Legend
                      verticalAlign="bottom"
                      height={36}
                      iconType="circle"
                      formatter={(value: string) => (
                        <span className="text-sm text-[var(--text-secondary)]">
                          {value}
                        </span>
                      )}
                    />
                  </PieChart>
                </ResponsiveContainer>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
