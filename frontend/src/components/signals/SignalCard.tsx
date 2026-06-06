import { Clock, Eye, EyeOff, MessageSquare, Plus } from "lucide-react";
import { ScoreBadge } from "./ScoreBadge";
import type { SignalResponse, SignalScoreResponse } from "@/api/signals";

interface SignalCardProps {
  signal: SignalResponse;
  score?: SignalScoreResponse | null;
  onViewDetail: (signalId: string) => void;
  onIgnore: (signalId: string) => void;
  onQueue?: (signalId: string) => void;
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

function PlatformIcon({ platform }: { platform: string }) {
  if (platform === "reddit") {
    return (
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FF4500]/10">
        <svg viewBox="0 0 24 24" fill="#FF4500" className="h-4 w-4">
          <path d="M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.744c.688 0 1.25.561 1.25 1.249a1.25 1.25 0 0 1-2.498.056l-2.597-.547-.8 3.747c1.824.07 3.48.632 4.674 1.488.308-.309.73-.491 1.207-.491.968 0 1.754.786 1.754 1.754 0 .716-.435 1.333-1.01 1.614a3.111 3.111 0 0 1 .042.52c0 2.694-3.13 4.87-7.004 4.87-3.874 0-7.004-2.176-7.004-4.87 0-.183.015-.366.043-.534A1.748 1.748 0 0 1 4.028 12c0-.968.786-1.754 1.754-1.754.463 0 .898.196 1.207.49 1.207-.883 2.878-1.43 4.744-1.487l.885-4.182a.342.342 0 0 1 .14-.197.35.35 0 0 1 .238-.042l2.906.617a1.214 1.214 0 0 1 1.108-.701zM9.25 12C8.561 12 8 12.562 8 13.25c0 .687.561 1.248 1.25 1.248.687 0 1.248-.561 1.248-1.249 0-.688-.561-1.249-1.249-1.249zm5.5 0c-.687 0-1.248.561-1.248 1.25 0 .687.561 1.248 1.249 1.248.688 0 1.249-.561 1.249-1.249 0-.687-.562-1.249-1.25-1.249zm-5.466 3.99a.327.327 0 0 0-.231.094.33.33 0 0 0 0 .463c.842.842 2.484.913 2.961.913.477 0 2.105-.056 2.961-.913a.361.361 0 0 0 .029-.463.33.33 0 0 0-.464 0c-.547.533-1.684.73-2.512.73-.828 0-1.979-.196-2.512-.73a.326.326 0 0 0-.232-.095z" />
        </svg>
      </div>
    );
  }

  if (platform === "hackernews") {
    return (
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FF6600]/10">
        <span className="text-[10px] font-bold text-[#FF6600]">HN</span>
      </div>
    );
  }

  if (platform === "github") {
    return (
      <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gray-200">
        <svg viewBox="0 0 24 24" fill="#181717" className="h-4 w-4">
          <path d="M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12" />
        </svg>
      </div>
    );
  }

  return (
    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0A66C2]/10">
      <svg viewBox="0 0 24 24" fill="#0A66C2" className="h-4 w-4">
        <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
      </svg>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, { bg: string; text: string }> = {
    new: { bg: "bg-blue-500/10", text: "text-blue-600" },
    scored: { bg: "bg-emerald-500/10", text: "text-emerald-600" },
    queued: { bg: "bg-amber-500/10", text: "text-amber-600" },
    executed: { bg: "bg-purple-500/10", text: "text-purple-600" },
    ignored: { bg: "bg-gray-500/10", text: "text-gray-500" },
  };

  const c = colors[status] ?? { bg: "bg-blue-500/10", text: "text-blue-600" };

  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${c.bg} ${c.text}`}
    >
      {status}
    </span>
  );
}

function EngagementBadge({ context }: { context: string }) {
  const isComment = context === "comment";
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-xs font-medium ${
        isComment
          ? "bg-violet-500/10 text-violet-600"
          : "bg-sky-500/10 text-sky-600"
      }`}
    >
      <MessageSquare size={10} />
      {context}
    </span>
  );
}

export function SignalCard({
  signal,
  score,
  onViewDetail,
  onIgnore,
  onQueue,
}: SignalCardProps) {
  return (
    <div className="group rounded-xl border border-[var(--border)] bg-[var(--card)] p-4 transition-shadow hover:shadow-md">
      {/* Header row */}
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <PlatformIcon platform={signal.platform} />
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={signal.status} />
            <EngagementBadge context={signal.engagement_context} />
            {score && <ScoreBadge score={score.overall_score} />}
            {score?.intent_class && (
              <span className="inline-flex items-center rounded-md bg-indigo-500/10 px-2 py-0.5 text-xs font-medium text-indigo-600">
                {score.intent_class}
              </span>
            )}
          </div>
        </div>
        <div className="flex items-center gap-1 text-xs text-[var(--text-muted)]">
          <Clock size={12} />
          <span>{timeAgo(signal.source_timestamp)}</span>
        </div>
      </div>

      {/* Content preview */}
      <p className="mt-3 line-clamp-2 text-sm leading-relaxed text-[var(--text-primary)]">
        {signal.content}
      </p>

      {/* Author info */}
      <div className="mt-3 flex items-center gap-2 text-xs text-[var(--text-secondary)]">
        <span className="font-medium">@{signal.author_handle}</span>
        {signal.company && (
          <>
            <span className="text-[var(--text-muted)]">at</span>
            <span>{signal.company}</span>
          </>
        )}
        {signal.platform === "reddit" && typeof signal.platform_metadata?.subreddit === "string" && (
          <>
            <span className="text-[var(--text-muted)]">in</span>
            <span className="text-[#FF4500]">
              r/{signal.platform_metadata.subreddit}
            </span>
          </>
        )}
        {signal.platform === "hackernews" && (
          <>
            <span className="text-[var(--text-muted)]">on</span>
            <span className="text-[#FF6600]">Hacker News</span>
          </>
        )}
        {signal.platform === "github" && typeof signal.platform_metadata?.repo === "string" && (
          <>
            <span className="text-[var(--text-muted)]">in</span>
            <span className="text-[#181717] dark:text-white">{signal.platform_metadata.repo}</span>
          </>
        )}
      </div>

      {/* Action buttons */}
      <div className="mt-4 flex items-center gap-2 border-t border-[var(--border)] pt-3">
        <button
          onClick={() => onViewDetail(signal.signal_id)}
          className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
        >
          <Eye size={14} />
          View Detail
        </button>
        {onQueue && signal.status !== "queued" && signal.status !== "executed" && (
          <button
            onClick={() => onQueue(signal.signal_id)}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-emerald-500/10 hover:text-emerald-600"
          >
            <Plus size={14} />
            Add to Queue
          </button>
        )}
        {signal.status !== "ignored" && (
          <button
            onClick={() => onIgnore(signal.signal_id)}
            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-red-500/10 hover:text-red-600"
          >
            <EyeOff size={14} />
            Ignore
          </button>
        )}
      </div>
    </div>
  );
}
