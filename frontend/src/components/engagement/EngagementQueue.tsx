import { Inbox, Loader2 } from "lucide-react";
import { ApprovalCard } from "./ApprovalCard";
import type { EngagementResponse } from "@/api/engagement";

interface EngagementQueueProps {
  engagements: EngagementResponse[];
  isLoading: boolean;
  onApprove: (id: string, contentFinal?: string) => void;
  onReject: (id: string, reason?: string) => void;
  approvingId: string | null;
  rejectingId: string | null;
}

function SkeletonCard() {
  return (
    <div className="animate-pulse overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)]">
      {/* Header skeleton */}
      <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-3">
        <div className="flex items-center gap-2">
          <div className="h-5 w-16 rounded-md bg-[var(--border)]" />
          <div className="h-5 w-24 rounded-md bg-[var(--border)]" />
          <div className="h-5 w-10 rounded-full bg-[var(--border)]" />
        </div>
        <div className="h-4 w-16 rounded bg-[var(--border)]" />
      </div>

      {/* Body skeleton */}
      <div className="flex flex-col gap-0 lg:flex-row">
        <div className="border-b border-[var(--border)] p-5 lg:w-[40%] lg:border-b-0 lg:border-r">
          <div className="mb-3 h-3 w-24 rounded bg-[var(--border)]" />
          <div className="space-y-2">
            <div className="h-3 w-full rounded bg-[var(--border)]" />
            <div className="h-3 w-full rounded bg-[var(--border)]" />
            <div className="h-3 w-3/4 rounded bg-[var(--border)]" />
            <div className="h-3 w-1/2 rounded bg-[var(--border)]" />
          </div>
        </div>
        <div className="flex-1 p-5">
          <div className="mb-3 h-3 w-32 rounded bg-[var(--border)]" />
          <div className="space-y-2">
            <div className="h-3 w-full rounded bg-[var(--border)]" />
            <div className="h-3 w-full rounded bg-[var(--border)]" />
            <div className="h-3 w-5/6 rounded bg-[var(--border)]" />
            <div className="h-3 w-full rounded bg-[var(--border)]" />
            <div className="h-3 w-2/3 rounded bg-[var(--border)]" />
          </div>
          <div className="mt-3 h-2 w-full rounded-full bg-[var(--border)]" />
        </div>
      </div>

      {/* Footer skeleton */}
      <div className="flex items-center justify-between border-t border-[var(--border)] px-5 py-3">
        <div className="h-4 w-48 rounded bg-[var(--border)]" />
        <div className="flex gap-2">
          <div className="h-8 w-20 rounded-lg bg-[var(--border)]" />
          <div className="h-8 w-32 rounded-lg bg-[var(--border)]" />
        </div>
      </div>
    </div>
  );
}

export function EngagementQueue({
  engagements,
  isLoading,
  onApprove,
  onReject,
  approvingId,
  rejectingId,
}: EngagementQueueProps) {
  if (isLoading) {
    return (
      <div className="space-y-4">
        <SkeletonCard />
        <SkeletonCard />
        <SkeletonCard />
      </div>
    );
  }

  if (engagements.length === 0) {
    return (
      <div className="flex h-80 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-emerald-500/10">
            <Inbox size={24} className="text-emerald-500" />
          </div>
          <p className="mt-3 text-sm font-medium text-[var(--text-secondary)]">
            No pending approvals
          </p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            All caught up! New engagements will appear here when signals are
            processed.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {engagements.map((engagement) => (
        <ApprovalCard
          key={engagement.engagement_id}
          engagement={engagement}
          onApprove={onApprove}
          onReject={onReject}
          isApproving={approvingId === engagement.engagement_id}
          isRejecting={rejectingId === engagement.engagement_id}
        />
      ))}
    </div>
  );
}
