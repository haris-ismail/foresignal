import { useState, useEffect, useCallback } from "react";
import {
  Inbox,
  Send,
  List,
  MessageSquare,
  Mail,
  CheckCircle2,
  Clock,
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Reply,
  Target,
  X,
  DollarSign,
  CalendarCheck,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { EngagementQueue } from "@/components/engagement/EngagementQueue";
import {
  useEngagementQueue,
  useEngagements,
  useEngagementStats,
  useApproveEngagement,
  useRejectEngagement,
  useSendEngagement,
  useRecordReply,
} from "@/hooks/useEngagement";
import { useCreateOutcome } from "@/hooks/useAnalytics";
import type { EngagementResponse } from "@/api/engagement";
import type { OutcomeCreateRequest } from "@/types";

// ── Tab types ──────────────────────────────────────────────

type TabKey = "pending" | "sent" | "all";

interface Tab {
  key: TabKey;
  label: string;
  icon: React.ReactNode;
  badge?: number;
}

// ── State badge ────────────────────────────────────────────

function StateBadge({ state }: { state: string }) {
  const config: Record<string, { bg: string; text: string; label: string }> = {
    detected: { bg: "bg-slate-500/10", text: "text-slate-500", label: "Detected" },
    scored: { bg: "bg-blue-500/10", text: "text-blue-600", label: "Scored" },
    queued: { bg: "bg-amber-500/10", text: "text-amber-600", label: "Queued" },
    approved: { bg: "bg-emerald-500/10", text: "text-emerald-600", label: "Approved" },
    rejected: { bg: "bg-red-500/10", text: "text-red-600", label: "Rejected" },
    sent: { bg: "bg-purple-500/10", text: "text-purple-600", label: "Sent" },
    awaiting_reply: { bg: "bg-cyan-500/10", text: "text-cyan-600", label: "Awaiting Reply" },
    escalated: { bg: "bg-orange-500/10", text: "text-orange-600", label: "Escalated" },
    done: { bg: "bg-green-500/10", text: "text-green-700", label: "Done" },
  };

  const c =
    config[state] || {
      bg: "bg-slate-500/10",
      text: "text-slate-500",
      label: "Detected",
    };

  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${c.bg} ${c.text}`}
    >
      {c.label}
    </span>
  );
}

function ActionBadge({ actionType }: { actionType: string }) {
  if (actionType === "dm") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-purple-500/10 px-2 py-0.5 text-xs font-medium text-purple-600">
        <Mail size={10} />
        DM
      </span>
    );
  }
  if (actionType === "comment") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-sky-500/10 px-2 py-0.5 text-xs font-medium text-sky-600">
        <MessageSquare size={10} />
        Comment
      </span>
    );
  }
  return (
    <span className="inline-flex items-center rounded-md bg-slate-500/10 px-2 py-0.5 text-xs font-medium text-slate-500">
      {actionType}
    </span>
  );
}

// ── Stats cards ────────────────────────────────────────────

interface StatCardProps {
  label: string;
  value: string | number;
  icon: React.ReactNode;
  iconBg: string;
  trend?: string;
}

function StatCard({ label, value, icon, iconBg, trend }: StatCardProps) {
  return (
    <div className="flex items-center gap-4 rounded-xl border border-[var(--border)] bg-[var(--card)] px-5 py-4 shadow-sm">
      <div
        className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-lg ${iconBg}`}
      >
        {icon}
      </div>
      <div>
        <p className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
          {value}
        </p>
        <p className="text-xs text-[var(--text-muted)]">{label}</p>
      </div>
      {trend && (
        <div className="ml-auto flex items-center gap-0.5 text-xs font-medium text-emerald-600">
          <ArrowUpRight size={12} />
          {trend}
        </div>
      )}
    </div>
  );
}

// ── Time formatting ────────────────────────────────────────

function formatDate(dateStr: string | null): string {
  if (!dateStr) return "-";
  const date = new Date(dateStr);
  return date.toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function timeAgo(dateStr: string): string {
  const now = new Date();
  const date = new Date(dateStr);
  const seconds = Math.floor((now.getTime() - date.getTime()) / 1000);

  if (seconds < 60) return "just now";
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 30) return `${days}d ago`;
  const months = Math.floor(days / 30);
  return `${months}mo ago`;
}

// ── Record Outcome Modal ────────────────────────────────────

interface RecordOutcomeModalProps {
  engagement: EngagementResponse;
  onClose: () => void;
}

function RecordOutcomeModal({ engagement, onClose }: RecordOutcomeModalProps) {
  const createOutcome = useCreateOutcome();

  const [meetingScheduled, setMeetingScheduled] = useState(false);
  const [meetingAt, setMeetingAt] = useState("");
  const [opportunityValue, setOpportunityValue] = useState("");
  const [closedStatus, setClosedStatus] = useState<"open" | "won" | "lost">("open");

  const handleSubmit = useCallback(() => {
    const payload: OutcomeCreateRequest = {
      signal_id: engagement.signal_id,
      engagement_id: engagement.engagement_id,
      meeting_scheduled: meetingScheduled,
    };

    if (meetingAt) {
      payload.meeting_at = new Date(meetingAt).toISOString();
    }
    if (opportunityValue && parseFloat(opportunityValue) > 0) {
      payload.opportunity_value = parseFloat(opportunityValue);
    }
    if (closedStatus) {
      payload.closed_status = closedStatus;
    }

    createOutcome.mutate(payload, {
      onSuccess: () => onClose(),
    });
  }, [
    engagement,
    meetingScheduled,
    meetingAt,
    opportunityValue,
    closedStatus,
    createOutcome,
    onClose,
  ]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm"
        onClick={onClose}
      />

      {/* Modal */}
      <div className="relative w-full max-w-md rounded-2xl border border-[var(--border)] bg-[var(--card)] p-6 shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-500/10">
              <Target size={16} className="text-emerald-600" />
            </div>
            <h3 className="text-base font-semibold text-[var(--text-primary)]">
              Record Outcome
            </h3>
          </div>
          <button
            onClick={onClose}
            className="rounded-md p-1 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
          >
            <X size={18} />
          </button>
        </div>

        {/* Signal info */}
        <div className="mt-3 rounded-lg bg-[var(--bg)] px-3 py-2">
          <p className="text-xs font-medium text-[var(--text-secondary)]">
            @{engagement.signal_author_handle || "unknown"}
          </p>
          <p className="mt-0.5 line-clamp-2 text-xs text-[var(--text-muted)]">
            {engagement.signal_content
              ? engagement.signal_content.substring(0, 120) + "..."
              : "No content"}
          </p>
        </div>

        {/* Form fields */}
        <div className="mt-4 space-y-4">
          {/* Meeting scheduled */}
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <CalendarCheck size={14} className="text-[var(--text-muted)]" />
              <label className="text-sm font-medium text-[var(--text-primary)]">
                Meeting Scheduled
              </label>
            </div>
            <button
              type="button"
              onClick={() => setMeetingScheduled(!meetingScheduled)}
              className={cn(
                "relative inline-flex h-5 w-9 shrink-0 cursor-pointer rounded-full transition-colors",
                meetingScheduled ? "bg-emerald-500" : "bg-slate-300"
              )}
            >
              <span
                className={cn(
                  "inline-block h-4 w-4 transform rounded-full bg-white shadow-sm transition-transform",
                  meetingScheduled ? "translate-x-4.5 mt-0.5 ml-0.5" : "translate-x-0.5 mt-0.5"
                )}
              />
            </button>
          </div>

          {/* Meeting date (conditional) */}
          {meetingScheduled && (
            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-[var(--text-secondary)]">
                Meeting Date
              </label>
              <input
                type="datetime-local"
                value={meetingAt}
                onChange={(e) => setMeetingAt(e.target.value)}
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-xs text-[var(--text-primary)] focus:border-[var(--primary)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]"
              />
            </div>
          )}

          {/* Opportunity value */}
          <div className="space-y-1.5">
            <label className="flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)]">
              <DollarSign size={12} />
              Opportunity Value
            </label>
            <div className="relative">
              <span className="absolute left-3 top-1/2 -translate-y-1/2 text-xs text-[var(--text-muted)]">
                $
              </span>
              <input
                type="number"
                min="0"
                step="100"
                value={opportunityValue}
                onChange={(e) => setOpportunityValue(e.target.value)}
                placeholder="0.00"
                className="w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] py-2 pl-7 pr-3 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--primary)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]"
              />
            </div>
          </div>

          {/* Closed status */}
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-[var(--text-secondary)]">
              Deal Status
            </label>
            <div className="flex gap-2">
              {(["open", "won", "lost"] as const).map((status) => (
                <button
                  key={status}
                  type="button"
                  onClick={() => setClosedStatus(status)}
                  className={cn(
                    "flex-1 rounded-lg border px-3 py-2 text-xs font-medium capitalize transition-colors",
                    closedStatus === status
                      ? status === "won"
                        ? "border-emerald-300 bg-emerald-50 text-emerald-700"
                        : status === "lost"
                          ? "border-red-300 bg-red-50 text-red-700"
                          : "border-[var(--primary)] bg-blue-50 text-[var(--primary)]"
                      : "border-[var(--border)] text-[var(--text-muted)] hover:bg-[var(--bg)]"
                  )}
                >
                  {status}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="mt-6 flex items-center justify-end gap-2">
          <button
            onClick={onClose}
            className="rounded-lg border border-[var(--border)] px-4 py-2 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)]"
          >
            Cancel
          </button>
          <button
            onClick={handleSubmit}
            disabled={createOutcome.isPending}
            className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
          >
            <Target size={12} />
            {createOutcome.isPending ? "Recording..." : "Record Outcome"}
          </button>
        </div>
      </div>
    </div>
  );
}

// ── Sent table ─────────────────────────────────────────────

interface SentTableProps {
  engagements: EngagementResponse[];
  isLoading: boolean;
  onSend: (id: string) => void;
  sendingId: string | null;
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
  onRecordOutcome: (engagement: EngagementResponse) => void;
  onMarkReply: (id: string) => void;
  markingReplyId: string | null;
}

function SentTable({
  engagements,
  isLoading,
  onSend,
  sendingId,
  page,
  totalPages,
  onPageChange,
  onRecordOutcome,
  onMarkReply,
  markingReplyId,
}: SentTableProps) {
  if (isLoading) {
    return (
      <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="animate-pulse p-6">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="mb-4 flex items-center gap-4">
              <div className="h-4 w-48 rounded bg-[var(--border)]" />
              <div className="h-4 w-20 rounded bg-[var(--border)]" />
              <div className="h-4 w-24 rounded bg-[var(--border)]" />
              <div className="h-4 w-20 rounded bg-[var(--border)]" />
              <div className="h-4 w-16 rounded bg-[var(--border)]" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (engagements.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="text-center">
          <Send size={32} className="mx-auto text-[var(--text-muted)]" />
          <p className="mt-3 text-sm font-medium text-[var(--text-secondary)]">
            No sent engagements yet
          </p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Approved engagements will appear here after sending
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-[var(--border)] bg-[var(--bg)]">
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Signal
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Action
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Status
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Sent At
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Delivery
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Reply
              </th>
              <th className="px-5 py-3 text-right text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Actions
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {engagements.map((eng) => {
              const isSentState = eng.state === "sent" || eng.state === "awaiting_reply" || eng.state === "done";

              return (
                <tr
                  key={eng.engagement_id}
                  className="transition-colors hover:bg-[var(--bg)]"
                >
                  <td className="max-w-[300px] px-5 py-3">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-medium text-[var(--text-secondary)]">
                        @{eng.signal_author_handle || "unknown"}
                      </span>
                    </div>
                    <p className="mt-0.5 line-clamp-1 text-xs text-[var(--text-muted)]">
                      {eng.signal_content
                        ? eng.signal_content.substring(0, 80) + "..."
                        : "No content"}
                    </p>
                  </td>
                  <td className="px-5 py-3">
                    <ActionBadge actionType={eng.action_type} />
                  </td>
                  <td className="px-5 py-3">
                    <StateBadge state={eng.state} />
                  </td>
                  <td className="px-5 py-3 text-xs text-[var(--text-secondary)]">
                    {formatDate(eng.sent_at)}
                  </td>
                  <td className="px-5 py-3">
                    {eng.delivery_status ? (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-600">
                        <CheckCircle2 size={12} />
                        {eng.delivery_status}
                      </span>
                    ) : (
                      <span className="text-xs text-[var(--text-muted)]">-</span>
                    )}
                  </td>
                  <td className="px-5 py-3">
                    {eng.reply_received ? (
                      <span className="inline-flex items-center gap-1 text-xs font-medium text-cyan-600">
                        <Reply size={12} />
                        {eng.reply_at ? timeAgo(eng.reply_at) : "Yes"}
                      </span>
                    ) : (
                      <span className="text-xs text-[var(--text-muted)]">No</span>
                    )}
                  </td>
                  <td className="px-5 py-3 text-right">
                    <div className="flex items-center justify-end gap-1.5">
                      {eng.state === "approved" && (
                        <button
                          onClick={() => onSend(eng.engagement_id)}
                          disabled={sendingId === eng.engagement_id}
                          className="inline-flex items-center gap-1 rounded-lg bg-[var(--primary)] px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
                        >
                          <Send size={12} />
                          {sendingId === eng.engagement_id ? "Sending..." : "Send"}
                        </button>
                      )}
                      {isSentState && !eng.reply_received && eng.state === "sent" && (
                        <button
                          onClick={() => onMarkReply(eng.engagement_id)}
                          disabled={markingReplyId === eng.engagement_id}
                          className="inline-flex items-center gap-1 rounded-lg border border-cyan-200 bg-cyan-50 px-3 py-1.5 text-xs font-medium text-cyan-700 transition-colors hover:bg-cyan-100 disabled:opacity-50"
                        >
                          <Reply size={12} />
                          {markingReplyId === eng.engagement_id ? "Saving..." : "Mark reply received"}
                        </button>
                      )}
                      {isSentState && (
                        <button
                          onClick={() => onRecordOutcome(eng)}
                          className="inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-medium text-emerald-700 transition-colors hover:bg-emerald-100"
                        >
                          <Target size={12} />
                          Record Outcome
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-[var(--border)] px-5 py-3">
          <span className="text-xs text-[var(--text-muted)]">
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-1">
            <button
              onClick={() => onPageChange(page - 1)}
              disabled={page <= 1}
              className="rounded-md p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)] disabled:opacity-30"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              onClick={() => onPageChange(page + 1)}
              disabled={page >= totalPages}
              className="rounded-md p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)] disabled:opacity-30"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── All engagements table ──────────────────────────────────

interface AllTableProps {
  engagements: EngagementResponse[];
  isLoading: boolean;
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
}

function AllTable({
  engagements,
  isLoading,
  page,
  totalPages,
  onPageChange,
}: AllTableProps) {
  if (isLoading) {
    return (
      <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="animate-pulse p-6">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="mb-4 flex items-center gap-4">
              <div className="h-4 w-48 rounded bg-[var(--border)]" />
              <div className="h-4 w-20 rounded bg-[var(--border)]" />
              <div className="h-4 w-20 rounded bg-[var(--border)]" />
              <div className="h-4 w-16 rounded bg-[var(--border)]" />
              <div className="h-4 w-20 rounded bg-[var(--border)]" />
            </div>
          ))}
        </div>
      </div>
    );
  }

  if (engagements.length === 0) {
    return (
      <div className="flex h-64 items-center justify-center rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
        <div className="text-center">
          <List size={32} className="mx-auto text-[var(--text-muted)]" />
          <p className="mt-3 text-sm font-medium text-[var(--text-secondary)]">
            No engagements yet
          </p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Create engagements from scored signals to get started
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm">
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-[var(--border)] bg-[var(--bg)]">
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Signal
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Action
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                State
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Score
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Created
              </th>
              <th className="px-5 py-3 text-left text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Reply
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border)]">
            {engagements.map((eng) => (
              <tr
                key={eng.engagement_id}
                className="transition-colors hover:bg-[var(--bg)]"
              >
                <td className="max-w-[300px] px-5 py-3">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-medium text-[var(--text-secondary)]">
                      @{eng.signal_author_handle || "unknown"}
                    </span>
                    {eng.signal_platform && (
                      <span
                        className={`inline-flex h-4 w-4 items-center justify-center rounded text-[8px] font-bold text-white ${
                          eng.signal_platform === "reddit"
                            ? "bg-[#FF4500]"
                            : "bg-[#0A66C2]"
                        }`}
                      >
                        {eng.signal_platform === "reddit" ? "R" : "L"}
                      </span>
                    )}
                  </div>
                  <p className="mt-0.5 line-clamp-1 text-xs text-[var(--text-muted)]">
                    {eng.signal_content
                      ? eng.signal_content.substring(0, 80) + "..."
                      : "No content"}
                  </p>
                </td>
                <td className="px-5 py-3">
                  <ActionBadge actionType={eng.action_type} />
                </td>
                <td className="px-5 py-3">
                  <StateBadge state={eng.state} />
                </td>
                <td className="px-5 py-3">
                  {eng.signal_score != null ? (
                    <span
                      className={`text-xs font-semibold ${
                        eng.signal_score >= 70
                          ? "text-emerald-600"
                          : eng.signal_score >= 40
                            ? "text-amber-600"
                            : "text-slate-500"
                      }`}
                    >
                      {Math.round(eng.signal_score)}
                    </span>
                  ) : (
                    <span className="text-xs text-[var(--text-muted)]">-</span>
                  )}
                </td>
                <td className="px-5 py-3 text-xs text-[var(--text-secondary)]">
                  {timeAgo(eng.created_at)}
                </td>
                <td className="px-5 py-3">
                  {eng.reply_received ? (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-cyan-600">
                      <Reply size={12} />
                      Yes
                    </span>
                  ) : (
                    <span className="text-xs text-[var(--text-muted)]">-</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Pagination */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-[var(--border)] px-5 py-3">
          <span className="text-xs text-[var(--text-muted)]">
            Page {page} of {totalPages}
          </span>
          <div className="flex items-center gap-1">
            <button
              onClick={() => onPageChange(page - 1)}
              disabled={page <= 1}
              className="rounded-md p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)] disabled:opacity-30"
            >
              <ChevronLeft size={16} />
            </button>
            <button
              onClick={() => onPageChange(page + 1)}
              disabled={page >= totalPages}
              className="rounded-md p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)] disabled:opacity-30"
            >
              <ChevronRight size={16} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Main Page Component ────────────────────────────────────

export default function EngagementPage() {
  const [activeTab, setActiveTab] = useState<TabKey>("pending");
  const [queuePage, setQueuePage] = useState(1);
  const [sentPage, setSentPage] = useState(1);
  const [allPage, setAllPage] = useState(1);
  const [approvingId, setApprovingId] = useState<string | null>(null);
  const [rejectingId, setRejectingId] = useState<string | null>(null);
  const [sendingId, setSendingId] = useState<string | null>(null);
  const [markingReplyId, setMarkingReplyId] = useState<string | null>(null);
  const [outcomeEngagement, setOutcomeEngagement] = useState<EngagementResponse | null>(null);

  // Data hooks
  const { data: statsData } = useEngagementStats();
  const { data: queueData, isLoading: queueLoading } = useEngagementQueue(
    queuePage,
    20
  );
  const { data: sentData, isLoading: sentLoading } = useEngagements({
    state: "sent",
    page: sentPage,
    page_size: 20,
  });
  // Also fetch approved for the "Sent" tab (to show send buttons)
  const { data: approvedData } = useEngagements({
    state: "approved",
    page: 1,
    page_size: 100,
  });
  const { data: allData, isLoading: allLoading } = useEngagements({
    page: allPage,
    page_size: 20,
  });

  // Mutations
  const approveMutation = useApproveEngagement();
  const rejectMutation = useRejectEngagement();
  const sendMutation = useSendEngagement();
  const replyMutation = useRecordReply();

  const pendingCount = statsData?.by_state?.queued || 0;
  const sentToday = statsData?.sent_today || 0;
  const replyRate = statsData?.reply_rate || 0;
  const totalEngagements = statsData?.total || 0;

  // Merge approved + sent for the "Sent" tab
  const sentTabItems = [
    ...(approvedData?.items || []),
    ...(sentData?.items || []),
  ];

  const tabs: Tab[] = [
    {
      key: "pending",
      label: "Pending Approval",
      icon: <Inbox size={16} />,
      badge: pendingCount,
    },
    { key: "sent", label: "Sent", icon: <Send size={16} /> },
    { key: "all", label: "All", icon: <List size={16} /> },
  ];

  // Handlers
  const handleApprove = useCallback(
    (id: string, contentFinal?: string) => {
      setApprovingId(id);
      approveMutation.mutate(
        { id, contentFinal },
        {
          onSettled: () => setApprovingId(null),
        }
      );
    },
    [approveMutation]
  );

  const handleReject = useCallback(
    (id: string, reason?: string) => {
      setRejectingId(id);
      rejectMutation.mutate(
        { id, reason },
        {
          onSettled: () => setRejectingId(null),
        }
      );
    },
    [rejectMutation]
  );

  const handleSend = useCallback(
    (id: string) => {
      setSendingId(id);
      sendMutation.mutate(id, {
        onSettled: () => setSendingId(null),
      });
    },
    [sendMutation]
  );

  const handleRecordOutcome = useCallback(
    (engagement: EngagementResponse) => {
      setOutcomeEngagement(engagement);
    },
    []
  );

  const handleMarkReply = useCallback(
    (id: string) => {
      setMarkingReplyId(id);
      replyMutation.mutate(id, {
        onSettled: () => setMarkingReplyId(null),
      });
    },
    [replyMutation]
  );

  // Keyboard shortcuts
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      // Only handle shortcuts when not typing in an input
      const target = e.target as HTMLElement;
      if (
        target.tagName === "INPUT" ||
        target.tagName === "TEXTAREA" ||
        target.isContentEditable
      ) {
        return;
      }

      if (activeTab !== "pending") return;

      const firstItem = queueData?.items?.[0];
      if (!firstItem) return;

      if (e.key === "a" || e.key === "A") {
        e.preventDefault();
        handleApprove(firstItem.engagement_id);
      } else if (e.key === "r" || e.key === "R") {
        e.preventDefault();
        handleReject(firstItem.engagement_id);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [activeTab, queueData, handleApprove, handleReject]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-emerald-500/10">
          <Inbox size={20} className="text-emerald-500" />
        </div>
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Engagement Queue
          </h1>
          <p className="text-sm text-[var(--text-secondary)]">
            Review, approve, and manage AI-generated outreach messages
          </p>
        </div>
      </div>

      {/* Stats row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Pending Approval"
          value={pendingCount}
          icon={<Clock size={20} className="text-amber-500" />}
          iconBg="bg-amber-500/10"
        />
        <StatCard
          label="Sent Today"
          value={sentToday}
          icon={<Send size={20} className="text-purple-500" />}
          iconBg="bg-purple-500/10"
        />
        <StatCard
          label="Reply Rate"
          value={`${replyRate.toFixed(1)}%`}
          icon={<Reply size={20} className="text-cyan-500" />}
          iconBg="bg-cyan-500/10"
        />
        <StatCard
          label="Total Engagements"
          value={totalEngagements}
          icon={<MessageSquare size={20} className="text-emerald-500" />}
          iconBg="bg-emerald-500/10"
        />
      </div>

      {/* Tabs */}
      <div className="border-b border-[var(--border)]">
        <nav className="-mb-px flex gap-6" aria-label="Tabs">
          {tabs.map((tab) => (
            <button
              key={tab.key}
              onClick={() => setActiveTab(tab.key)}
              className={cn(
                "group flex items-center gap-2 border-b-2 pb-3 pt-1 text-sm font-medium transition-colors",
                activeTab === tab.key
                  ? "border-[var(--primary)] text-[var(--primary)]"
                  : "border-transparent text-[var(--text-muted)] hover:border-[var(--border)] hover:text-[var(--text-secondary)]"
              )}
            >
              {tab.icon}
              {tab.label}
              {tab.badge !== undefined && tab.badge > 0 && (
                <span
                  className={cn(
                    "flex h-5 min-w-[20px] items-center justify-center rounded-full px-1.5 text-xs font-semibold",
                    activeTab === tab.key
                      ? "bg-[var(--primary)] text-white"
                      : "bg-[var(--border)] text-[var(--text-muted)]"
                  )}
                >
                  {tab.badge > 99 ? "99+" : tab.badge}
                </span>
              )}
            </button>
          ))}
        </nav>
      </div>

      {/* Tab Content */}
      {activeTab === "pending" && (
        <EngagementQueue
          engagements={queueData?.items || []}
          isLoading={queueLoading}
          onApprove={handleApprove}
          onReject={handleReject}
          approvingId={approvingId}
          rejectingId={rejectingId}
        />
      )}

      {activeTab === "sent" && (
        <SentTable
          engagements={sentTabItems}
          isLoading={sentLoading}
          onSend={handleSend}
          sendingId={sendingId}
          page={sentPage}
          totalPages={sentData?.total_pages || 1}
          onPageChange={setSentPage}
          onRecordOutcome={handleRecordOutcome}
          onMarkReply={handleMarkReply}
          markingReplyId={markingReplyId}
        />
      )}

      {activeTab === "all" && (
        <AllTable
          engagements={allData?.items || []}
          isLoading={allLoading}
          page={allPage}
          totalPages={allData?.total_pages || 1}
          onPageChange={setAllPage}
        />
      )}

      {/* Record Outcome Modal */}
      {outcomeEngagement && (
        <RecordOutcomeModal
          engagement={outcomeEngagement}
          onClose={() => setOutcomeEngagement(null)}
        />
      )}
    </div>
  );
}
