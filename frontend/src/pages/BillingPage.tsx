import { useState } from "react";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CreditCard,
  Check,
  X,
  Zap,
  Crown,
  Rocket,
  AlertTriangle,
  Loader2,
  ArrowUpRight,
} from "lucide-react";
import { QUERY_KEYS } from "@/lib/constants";
import { getInvoices, getPlanInfo, upgradePlan } from "@/api/billing";
import type { InvoiceItem, PlanInfoResponse, UpgradeRequest } from "@/api/billing";

// ── Plan Definitions ────────────────────────────────────────

interface PlanFeature {
  label: string;
  starter: boolean | string;
  growth: boolean | string;
  pro: boolean | string;
}

const PLAN_FEATURES: PlanFeature[] = [
  { label: "Signals per month", starter: "500", growth: "5,000", pro: "Unlimited" },
  { label: "Team members", starter: "2", growth: "10", pro: "Unlimited" },
  { label: "Reddit monitoring", starter: true, growth: true, pro: true },
  { label: "AI signal scoring", starter: true, growth: true, pro: true },
  { label: "Basic dashboard", starter: true, growth: true, pro: true },
  { label: "HubSpot read-only", starter: true, growth: true, pro: true },
  { label: "AI agent (with approval)", starter: false, growth: true, pro: true },
  { label: "CRM write access", starter: false, growth: true, pro: true },
  { label: "Full analytics", starter: false, growth: true, pro: true },
  { label: "Priority support", starter: false, growth: true, pro: true },
  { label: "Autonomous DM (Mode B)", starter: false, growth: false, pro: true },
  { label: "Full LangGraph pipeline", starter: false, growth: false, pro: true },
  { label: "Custom ICP configuration", starter: false, growth: false, pro: true },
  { label: "API access", starter: false, growth: false, pro: true },
  { label: "Dedicated CSM", starter: false, growth: false, pro: true },
];

interface PlanMeta {
  name: string;
  price: number;
  icon: typeof Zap;
  color: string;
  badge?: string;
}

const PLAN_META: Record<PlanKey, PlanMeta> = {
  starter: { name: "Starter", price: 99, icon: Zap, color: "text-blue-500" },
  growth: { name: "Growth", price: 399, icon: Rocket, color: "text-orange-500", badge: "MOST POPULAR" },
  pro: { name: "Pro", price: 999, icon: Crown, color: "text-purple-500" },
};

type PlanKey = "starter" | "growth" | "pro";

// ── Usage Bar Component ─────────────────────────────────────

function UsageBar({ current, limit, percentage }: { current: number; limit: number; percentage: number }) {
  const isUnlimited = limit === -1;
  const barColor =
    percentage >= 100
      ? "bg-red-500"
      : percentage >= 80
        ? "bg-yellow-500"
        : "bg-emerald-500";

  const bgColor =
    percentage >= 100
      ? "bg-red-100"
      : percentage >= 80
        ? "bg-yellow-100"
        : "bg-emerald-100";

  return (
    <div className="mt-4 space-y-2">
      <div className="flex items-center justify-between text-sm">
        <span className="text-[var(--text-secondary)]">
          {isUnlimited
            ? `${current.toLocaleString()} signals used this month`
            : `${current.toLocaleString()} of ${limit.toLocaleString()} signals used this month`}
        </span>
        {!isUnlimited && (
          <span className="font-medium text-[var(--text-primary)]">{percentage}%</span>
        )}
      </div>
      {!isUnlimited && (
        <div className={`h-2.5 w-full overflow-hidden rounded-full ${bgColor}`}>
          <div
            className={`h-full rounded-full transition-all duration-500 ${barColor}`}
            style={{ width: `${Math.min(percentage, 100)}%` }}
          />
        </div>
      )}
    </div>
  );
}

// ── Feature Cell Component ──────────────────────────────────

function FeatureCell({ value }: { value: boolean | string }) {
  if (typeof value === "string") {
    return <span className="text-sm font-medium text-[var(--text-primary)]">{value}</span>;
  }
  return value ? (
    <Check size={16} className="text-emerald-500" />
  ) : (
    <X size={16} className="text-slate-300" />
  );
}

// ── Main Component ──────────────────────────────────────────

export default function BillingPage() {
  const queryClient = useQueryClient();
  const [upgradingTo, setUpgradingTo] = useState<string | null>(null);

  const {
    data: planInfo,
    isLoading,
    isError,
  } = useQuery<PlanInfoResponse>({
    queryKey: QUERY_KEYS.billing,
    queryFn: getPlanInfo,
  });

  const { data: invoices = [] } = useQuery<InvoiceItem[]>({
    queryKey: ["billing", "invoices"],
    queryFn: getInvoices,
  });

  const upgradeMutation = useMutation({
    mutationFn: (data: UpgradeRequest) => upgradePlan(data),
    onSuccess: (response) => {
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.billing });
      queryClient.invalidateQueries({ queryKey: QUERY_KEYS.organization });
      toast.success(`Upgraded to ${response.new_plan} plan!`);
      setUpgradingTo(null);
    },
    onError: () => {
      toast.error("Failed to upgrade plan. Please try again.");
      setUpgradingTo(null);
    },
  });

  const handleUpgrade = (plan: "growth" | "pro") => {
    setUpgradingTo(plan);
    upgradeMutation.mutate({ plan });
  };

  const currentPlan: PlanKey = planInfo?.plan ?? "starter";
  const signalCount = planInfo?.signal_count_month ?? 0;
  const signalLimit = planInfo?.limits.signals_per_month ?? 500;
  const usagePercentage = planInfo?.usage_percentage ?? 0;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-orange-500/10">
          <CreditCard size={20} className="text-orange-500" />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Billing
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Manage your subscription and billing details
          </p>
        </div>
      </div>

      {/* Loading State */}
      {isLoading && (
        <div className="flex h-48 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
          <Loader2 size={24} className="animate-spin text-[var(--text-muted)]" />
        </div>
      )}

      {/* Error State */}
      {isError && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-6 shadow-sm">
          <p className="text-sm text-red-600">
            Failed to load billing information. Please refresh and try again.
          </p>
        </div>
      )}

      {/* Current Plan Card */}
      {planInfo && (
        <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-sm">
          <div className="flex items-start justify-between">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-semibold text-[var(--text-primary)]">
                  Current Plan
                </h2>
                <span
                  className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    currentPlan === "pro"
                      ? "bg-purple-100 text-purple-700"
                      : currentPlan === "growth"
                        ? "bg-orange-100 text-orange-700"
                        : "bg-blue-100 text-blue-700"
                  }`}
                >
                  {PLAN_META[currentPlan]?.name ?? "Starter"}
                </span>
              </div>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                You&apos;re on the{" "}
                <span className="font-medium text-[var(--text-primary)]">
                  {PLAN_META[currentPlan]?.name ?? "Starter"}
                </span>{" "}
                plan
              </p>
            </div>
            <div className="text-right">
              <div className="flex items-baseline gap-1">
                <span className="text-3xl font-bold text-[var(--text-primary)]">
                  ${PLAN_META[currentPlan]?.price ?? 99}
                </span>
                <span className="text-sm text-[var(--text-muted)]">/mo</span>
              </div>
            </div>
          </div>

          <UsageBar
            current={signalCount}
            limit={signalLimit}
            percentage={usagePercentage}
          />

          {/* Warning Messages */}
          {usagePercentage >= 100 && signalLimit !== -1 && (
            <div className="mt-4 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3">
              <AlertTriangle size={16} className="mt-0.5 shrink-0 text-red-500" />
              <div>
                <p className="text-sm font-medium text-red-700">
                  Signal limit reached
                </p>
                <p className="mt-0.5 text-xs text-red-600">
                  You have used all {signalLimit.toLocaleString()} signals for this month.
                  Upgrade your plan to continue monitoring signals.
                </p>
                {currentPlan !== "pro" && (
                  <button
                    onClick={() =>
                      handleUpgrade(currentPlan === "starter" ? "growth" : "pro")
                    }
                    disabled={upgradeMutation.isPending}
                    className="mt-2 inline-flex items-center gap-1 rounded-md bg-red-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-red-700 disabled:opacity-50"
                  >
                    <ArrowUpRight size={12} />
                    Upgrade now
                  </button>
                )}
              </div>
            </div>
          )}

          {usagePercentage >= 80 && usagePercentage < 100 && signalLimit !== -1 && (
            <div className="mt-4 flex items-start gap-2 rounded-lg border border-yellow-200 bg-yellow-50 p-3">
              <AlertTriangle size={16} className="mt-0.5 shrink-0 text-yellow-600" />
              <div>
                <p className="text-sm font-medium text-yellow-700">
                  Approaching signal limit
                </p>
                <p className="mt-0.5 text-xs text-yellow-600">
                  You have used {usagePercentage}% of your monthly signal quota.
                  Consider upgrading before you hit the limit.
                </p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Plan Comparison */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="border-b border-[var(--border)] p-6">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">
            Compare Plans
          </h2>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Choose the plan that fits your team&apos;s needs
          </p>
        </div>

        {/* Plan Headers */}
        <div className="grid grid-cols-4 border-b border-[var(--border)]">
          <div className="p-4" />
          {(["starter", "growth", "pro"] as const).map((plan) => {
            const meta: PlanMeta = PLAN_META[plan];
            const isCurrent = currentPlan === plan;
            const Icon = meta.icon;

            return (
              <div
                key={plan}
                className={`relative p-4 text-center ${
                  isCurrent ? "bg-[var(--primary)]/5" : ""
                } ${plan === "growth" ? "border-x border-[var(--border)]" : ""}`}
              >
                {meta.badge && (
                  <span className="absolute -top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 rounded-full bg-orange-500 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white">
                    {meta.badge}
                  </span>
                )}
                <div className="flex items-center justify-center gap-1.5">
                  <Icon size={16} className={meta.color} />
                  <span className="text-sm font-semibold text-[var(--text-primary)]">
                    {meta.name}
                  </span>
                </div>
                <div className="mt-2 flex items-baseline justify-center gap-0.5">
                  <span className="text-2xl font-bold text-[var(--text-primary)]">
                    ${meta.price}
                  </span>
                  <span className="text-xs text-[var(--text-muted)]">/mo</span>
                </div>
                <div className="mt-3">
                  {isCurrent ? (
                    <span className="inline-flex items-center rounded-lg border border-[var(--primary)] bg-[var(--primary)]/10 px-3 py-1.5 text-xs font-semibold text-[var(--primary)]">
                      Current Plan
                    </span>
                  ) : (
                    <button
                      onClick={() => {
                        if (plan === "growth" || plan === "pro") {
                          const planOrder = ["starter", "growth", "pro"];
                          const currentIdx = planOrder.indexOf(currentPlan);
                          const targetIdx = planOrder.indexOf(plan);
                          if (targetIdx > currentIdx) {
                            handleUpgrade(plan);
                          }
                        }
                      }}
                      disabled={
                        upgradeMutation.isPending ||
                        (["starter", "growth", "pro"].indexOf(plan) <=
                          ["starter", "growth", "pro"].indexOf(currentPlan))
                      }
                      className="inline-flex items-center gap-1 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-[var(--primary-dark)] disabled:cursor-not-allowed disabled:opacity-40"
                    >
                      {upgradingTo === plan ? (
                        <Loader2 size={12} className="animate-spin" />
                      ) : (
                        <ArrowUpRight size={12} />
                      )}
                      {["starter", "growth", "pro"].indexOf(plan) <=
                      ["starter", "growth", "pro"].indexOf(currentPlan)
                        ? "Current or Lower"
                        : "Upgrade"}
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        {/* Feature Rows */}
        <div className="divide-y divide-[var(--border)]">
          {PLAN_FEATURES.map((feature) => (
            <div
              key={feature.label}
              className="grid grid-cols-4 items-center"
            >
              <div className="p-3 pl-4">
                <span className="text-sm text-[var(--text-secondary)]">
                  {feature.label}
                </span>
              </div>
              {(["starter", "growth", "pro"] as const).map((plan) => (
                <div
                  key={plan}
                  className={`flex items-center justify-center p-3 ${
                    currentPlan === plan ? "bg-[var(--primary)]/5" : ""
                  } ${plan === "growth" ? "border-x border-[var(--border)]" : ""}`}
                >
                  <FeatureCell value={feature[plan]} />
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {/* Invoice History */}
      <div className="rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="border-b border-[var(--border)] p-6">
          <h2 className="text-lg font-semibold text-[var(--text-primary)]">
            Invoice History
          </h2>
          <p className="mt-1 text-sm text-[var(--text-secondary)]">
            Your past invoices and payment receipts
          </p>
        </div>
        {invoices.length === 0 ? (
          <div className="flex h-32 items-center justify-center">
            <p className="text-sm text-[var(--text-muted)]">
              No invoices yet. Your first invoice will appear here after your billing cycle.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-[var(--border)]">
            {invoices.map((invoice) => (
              <div
                key={invoice.id}
                className="flex items-center justify-between px-6 py-3 text-sm"
              >
                <div>
                  <p className="font-medium text-[var(--text-primary)]">{invoice.id}</p>
                  <p className="text-xs text-[var(--text-muted)]">
                    {new Date(invoice.date).toLocaleDateString()} · {invoice.plan}
                  </p>
                </div>
                <div className="flex items-center gap-4">
                  <span className="font-mono-num font-medium text-[var(--text-primary)]">
                    ${invoice.amount}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                      invoice.status === "paid"
                        ? "bg-emerald-500/10 text-emerald-600"
                        : invoice.status === "pending"
                          ? "bg-amber-500/10 text-amber-600"
                          : "bg-red-500/10 text-red-600"
                    }`}
                  >
                    {invoice.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
