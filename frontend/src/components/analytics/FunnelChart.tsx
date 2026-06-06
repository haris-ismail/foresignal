import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
  LabelList,
} from "recharts";
import type { FunnelStage } from "@/types";

interface FunnelChartProps {
  data: FunnelStage[];
  loading?: boolean;
}

const FUNNEL_COLORS = [
  "#3B82F6", // blue-500
  "#6366F1", // indigo-500
  "#8B5CF6", // violet-500
  "#A855F7", // purple-500
  "#22C55E", // green-500
  "#10B981", // emerald-500
  "#059669", // emerald-600
];

interface ConversionLabelProps {
  x?: number;
  y?: number;
  width?: number;
  height?: number;
  index?: number;
  data: FunnelStage[];
}

function ConversionLabel({ x = 0, y = 0, height = 0, index = 0, data }: ConversionLabelProps) {
  if (index === 0 || index >= data.length) return null;
  const stage = data[index];
  if (!stage) return null;

  return (
    <text
      x={x - 8}
      y={y + height / 2}
      textAnchor="end"
      dominantBaseline="middle"
      className="text-[10px] fill-slate-400"
    >
      {stage.conversion_rate.toFixed(1)}%
    </text>
  );
}

interface CustomTooltipProps {
  active?: boolean;
  payload?: Array<{
    payload: FunnelStage;
    value: number;
  }>;
}

function CustomTooltip({ active, payload }: CustomTooltipProps) {
  if (!active || !payload || payload.length === 0) return null;
  const stage = payload[0]?.payload;
  if (!stage) return null;

  return (
    <div className="rounded-lg border border-[var(--border)] bg-[var(--card)] px-3 py-2 shadow-lg">
      <p className="text-sm font-semibold text-[var(--text-primary)]">
        {stage.stage}
      </p>
      <p className="text-sm text-slate-500">
        Count: <span className="font-medium text-[var(--text-primary)]">{stage.count.toLocaleString()}</span>
      </p>
      <p className="text-sm text-slate-500">
        Conversion: <span className="font-medium text-[var(--text-primary)]">{stage.conversion_rate.toFixed(1)}%</span>
      </p>
    </div>
  );
}

function FunnelChartSkeleton() {
  return (
    <div className="animate-pulse space-y-3 p-6">
      {Array.from({ length: 7 }).map((_, i) => (
        <div
          key={i}
          className="h-8 rounded bg-slate-200"
          style={{ width: `${100 - i * 10}%` }}
        />
      ))}
    </div>
  );
}

export default function FunnelChart({ data, loading = false }: FunnelChartProps) {
  if (loading) {
    return (
      <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="border-b border-[var(--border)] px-6 py-4">
          <h3 className="text-base font-semibold text-[var(--text-primary)]">
            Signal-to-Revenue Funnel
          </h3>
        </div>
        <FunnelChartSkeleton />
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
      <div className="border-b border-[var(--border)] px-6 py-4">
        <h3 className="text-base font-semibold text-[var(--text-primary)]">
          Signal-to-Revenue Funnel
        </h3>
        <p className="text-sm text-slate-500">Conversion through each stage</p>
      </div>
      <div className="p-4">
        <ResponsiveContainer width="100%" height={320}>
          <BarChart
            data={data}
            layout="vertical"
            margin={{ top: 10, right: 40, left: 120, bottom: 10 }}
          >
            <XAxis type="number" hide />
            <YAxis
              type="category"
              dataKey="stage"
              width={110}
              tick={{ fontSize: 13, fill: "var(--text-secondary)" }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip content={<CustomTooltip />} cursor={false} />
            <Bar
              dataKey="count"
              radius={[0, 6, 6, 0]}
              barSize={32}
            >
              {data.map((_, index) => (
                <Cell
                  key={`cell-${index}`}
                  fill={FUNNEL_COLORS[index % FUNNEL_COLORS.length]}
                />
              ))}
              <LabelList
                dataKey="count"
                position="right"
                style={{ fontSize: 12, fill: "var(--text-secondary)" }}
                formatter={(value: number) => value.toLocaleString()}
              />
            </Bar>
          </BarChart>
        </ResponsiveContainer>

        {/* Conversion rate badges */}
        <div className="mt-4 flex flex-wrap gap-2 px-2">
          {data.slice(1).map((stage, i) => (
            <div
              key={stage.stage}
              className="flex items-center gap-1.5 rounded-full border border-[var(--border)] px-3 py-1"
            >
              <span className="text-xs text-slate-500">
                {data[i]?.stage ?? "Previous"} &rarr; {stage.stage}
              </span>
              <span
                className="text-xs font-semibold"
                style={{ color: FUNNEL_COLORS[(i + 1) % FUNNEL_COLORS.length] }}
              >
                {stage.conversion_rate.toFixed(1)}%
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
