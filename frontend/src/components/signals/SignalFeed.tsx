import { Activity } from "lucide-react";
import { SignalCard } from "./SignalCard";
import type { SignalResponse } from "@/api/signals";

interface SignalFeedProps {
  signals: SignalResponse[];
  loading: boolean;
  onViewDetail: (signalId: string) => void;
  onIgnore: (signalId: string) => void;
  onQueue?: (signalId: string) => void;
}

function SkeletonCard() {
  return (
    <div className="animate-pulse rounded-xl border border-[var(--border)] bg-[var(--card)] p-4">
      <div className="flex items-start justify-between">
        <div className="flex items-center gap-3">
          <div className="h-8 w-8 rounded-lg bg-[var(--border)]" />
          <div className="flex gap-2">
            <div className="h-5 w-12 rounded-md bg-[var(--border)]" />
            <div className="h-5 w-16 rounded-md bg-[var(--border)]" />
          </div>
        </div>
        <div className="h-4 w-16 rounded bg-[var(--border)]" />
      </div>
      <div className="mt-3 space-y-2">
        <div className="h-4 w-full rounded bg-[var(--border)]" />
        <div className="h-4 w-3/4 rounded bg-[var(--border)]" />
      </div>
      <div className="mt-3 flex gap-2">
        <div className="h-3 w-20 rounded bg-[var(--border)]" />
        <div className="h-3 w-16 rounded bg-[var(--border)]" />
      </div>
      <div className="mt-4 border-t border-[var(--border)] pt-3">
        <div className="flex gap-2">
          <div className="h-7 w-24 rounded-lg bg-[var(--border)]" />
          <div className="h-7 w-24 rounded-lg bg-[var(--border)]" />
        </div>
      </div>
    </div>
  );
}

export function SignalFeed({
  signals,
  loading,
  onViewDetail,
  onIgnore,
  onQueue,
}: SignalFeedProps) {
  if (loading) {
    return (
      <div className="space-y-4">
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  if (signals.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)]">
        <div className="text-center">
          <Activity
            size={40}
            className="mx-auto text-[var(--text-muted)]"
          />
          <p className="mt-3 text-sm font-medium text-[var(--text-secondary)]">
            No signals found
          </p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Adjust your filters or trigger a new ingestion
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {signals.map((signal) => (
        <SignalCard
          key={signal.signal_id}
          signal={signal}
          onViewDetail={onViewDetail}
          onIgnore={onIgnore}
          onQueue={onQueue}
        />
      ))}
    </div>
  );
}
