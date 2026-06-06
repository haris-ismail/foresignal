import { type LucideIcon, TrendingUp, TrendingDown } from "lucide-react";

type FormatType = "number" | "currency" | "percentage";

interface KPICardProps {
  title: string;
  value: number;
  icon: LucideIcon;
  iconColor?: string;
  iconBgColor?: string;
  trend?: number;
  format?: FormatType;
  loading?: boolean;
}

function formatValue(value: number, format: FormatType): string {
  switch (format) {
    case "currency":
      return new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        minimumFractionDigits: 0,
        maximumFractionDigits: 0,
      }).format(value);
    case "percentage":
      return `${value.toFixed(1)}%`;
    case "number":
    default:
      return new Intl.NumberFormat("en-US").format(value);
  }
}

function KPICardSkeleton() {
  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-sm animate-pulse">
      <div className="flex items-center justify-between">
        <div className="h-9 w-9 rounded-lg bg-slate-200" />
      </div>
      <div className="mt-3 h-4 w-24 rounded bg-slate-200" />
      <div className="mt-2 h-8 w-32 rounded bg-slate-200" />
      <div className="mt-2 h-3 w-20 rounded bg-slate-200" />
    </div>
  );
}

export default function KPICard({
  title,
  value,
  icon: Icon,
  iconColor = "text-blue-600",
  iconBgColor = "bg-blue-50",
  trend,
  format = "number",
  loading = false,
}: KPICardProps) {
  if (loading) {
    return <KPICardSkeleton />;
  }

  const isPositive = trend !== undefined && trend >= 0;
  const trendColor = isPositive ? "text-emerald-600" : "text-red-500";
  const TrendIcon = isPositive ? TrendingUp : TrendingDown;

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-5 shadow-sm transition-shadow hover:shadow-md">
      <div className="flex items-center justify-between">
        <div
          className={`flex h-9 w-9 items-center justify-center rounded-lg ${iconBgColor}`}
        >
          <Icon size={18} className={iconColor} />
        </div>
        {trend !== undefined && (
          <div className={`flex items-center gap-1 text-xs font-medium ${trendColor}`}>
            <TrendIcon size={14} />
            <span>{Math.abs(trend).toFixed(1)}%</span>
          </div>
        )}
      </div>
      <p className="mt-3 text-sm font-medium text-slate-500">{title}</p>
      <p className="mt-1 text-3xl font-bold text-[var(--text-primary)]">
        {formatValue(value, format)}
      </p>
    </div>
  );
}
