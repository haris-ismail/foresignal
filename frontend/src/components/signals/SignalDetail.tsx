import { ExternalLink, MessageSquare, Send, X } from "lucide-react";
import { ScoreBadge } from "./ScoreBadge";
import type { SignalDetailResponse } from "@/api/signals";

interface SignalDetailProps {
  signal: SignalDetailResponse | null;
  loading: boolean;
  onClose: () => void;
  onGenerateOutreach?: (signalId: string) => void;
}

function ScoreBar({ label, value }: { label: string; value: number }) {
  const rounded = Math.round(value);
  let barColor: string;
  if (rounded >= 70) barColor = "#059669";
  else if (rounded >= 40) barColor = "#D97706";
  else barColor = "#64748B";

  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-[var(--text-secondary)]">{label}</span>
        <span className="font-medium text-[var(--text-primary)]">
          {rounded}
        </span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--border)]">
        <div
          className="h-full rounded-full transition-all duration-500"
          style={{
            width: `${Math.min(rounded, 100)}%`,
            backgroundColor: barColor,
          }}
        />
      </div>
    </div>
  );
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

export function SignalDetail({
  signal,
  loading,
  onClose,
  onGenerateOutreach,
}: SignalDetailProps) {
  if (loading) {
    return (
      <div className="fixed inset-0 z-50 flex items-start justify-end">
        <div
          className="absolute inset-0 bg-black/40"
          onClick={onClose}
        />
        <div className="relative z-10 flex h-full w-full max-w-lg flex-col overflow-y-auto bg-[var(--card)] shadow-xl">
          <div className="animate-pulse space-y-4 p-6">
            <div className="h-6 w-48 rounded bg-[var(--border)]" />
            <div className="h-4 w-full rounded bg-[var(--border)]" />
            <div className="h-4 w-3/4 rounded bg-[var(--border)]" />
            <div className="h-32 w-full rounded bg-[var(--border)]" />
          </div>
        </div>
      </div>
    );
  }

  if (!signal) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-start justify-end">
      <div
        className="absolute inset-0 bg-black/40"
        onClick={onClose}
      />
      <div className="relative z-10 flex h-full w-full max-w-lg flex-col bg-[var(--card)] shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-[var(--border)] p-4">
          <div className="flex items-center gap-3">
            <h2 className="text-lg font-semibold text-[var(--text-primary)]">
              Signal Detail
            </h2>
            {signal.score && (
              <ScoreBadge score={signal.score.overall_score} />
            )}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
          >
            <X size={20} />
          </button>
        </div>

        {/* Scrollable content */}
        <div className="flex-1 overflow-y-auto p-4 space-y-6">
          {/* Platform & meta */}
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span
              className={`inline-flex items-center rounded-md px-2 py-0.5 font-medium ${
                signal.platform === "reddit"
                  ? "bg-[#FF4500]/10 text-[#FF4500]"
                  : "bg-[#0A66C2]/10 text-[#0A66C2]"
              }`}
            >
              {signal.platform}
            </span>
            <span className="inline-flex items-center gap-1 rounded-md bg-violet-500/10 px-2 py-0.5 font-medium text-violet-600">
              <MessageSquare size={10} />
              {signal.engagement_context}
            </span>
            <span className="text-[var(--text-muted)]">
              {timeAgo(signal.source_timestamp)}
            </span>
          </div>

          {/* Author */}
          <div className="text-sm text-[var(--text-secondary)]">
            <span className="font-medium text-[var(--text-primary)]">
              @{signal.author_handle}
            </span>
            {signal.company && (
              <span> at {signal.company}</span>
            )}
            {signal.author_role && (
              <span> -- {signal.author_role}</span>
            )}
          </div>

          {/* Full content */}
          <div className="rounded-lg border border-[var(--border)] bg-[var(--bg)] p-4">
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-[var(--text-primary)]">
              {signal.content}
            </p>
          </div>

          {/* Link */}
          <a
            href={signal.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-blue-600 hover:underline"
          >
            <ExternalLink size={14} />
            View original
          </a>

          {/* Score breakdown */}
          {signal.score && (
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                Score Breakdown
              </h3>
              <ScoreBar
                label="ICP Match"
                value={signal.score.icp_match_score}
              />
              <ScoreBar
                label="Authority"
                value={signal.score.authority_score}
              />
              <ScoreBar
                label="Intent"
                value={signal.score.intent_score}
              />
              <ScoreBar
                label="Urgency"
                value={signal.score.urgency_score}
              />
              <ScoreBar
                label="Revenue Potential"
                value={signal.score.revenue_potential_score}
              />
            </div>
          )}

          {/* Metadata section */}
          {signal.score && (
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                Metadata
              </h3>
              <div className="space-y-2 text-sm">
                {signal.score.pain_point && (
                  <div>
                    <span className="text-[var(--text-muted)]">
                      Pain Point:{" "}
                    </span>
                    <span className="text-[var(--text-primary)]">
                      {signal.score.pain_point}
                    </span>
                  </div>
                )}
                {signal.score.buying_stage && (
                  <div>
                    <span className="text-[var(--text-muted)]">
                      Buying Stage:{" "}
                    </span>
                    <span className="text-[var(--text-primary)]">
                      {signal.score.buying_stage}
                    </span>
                  </div>
                )}
                {signal.score.competitive_mentions &&
                  signal.score.competitive_mentions.length > 0 && (
                    <div>
                      <span className="text-[var(--text-muted)]">
                        Competitive Mentions:{" "}
                      </span>
                      <div className="mt-1 flex flex-wrap gap-1">
                        {signal.score.competitive_mentions.map(
                          (mention, idx) => (
                            <span
                              key={idx}
                              className="inline-flex rounded-md bg-red-500/10 px-2 py-0.5 text-xs font-medium text-red-600"
                            >
                              {mention}
                            </span>
                          )
                        )}
                      </div>
                    </div>
                  )}
                {signal.score.intent_class && (
                  <div>
                    <span className="text-[var(--text-muted)]">
                      Intent Class:{" "}
                    </span>
                    <span className="inline-flex rounded-md bg-indigo-500/10 px-2 py-0.5 text-xs font-medium text-indigo-600">
                      {signal.score.intent_class}
                    </span>
                  </div>
                )}
              </div>
            </div>
          )}

          {/* Engagement history */}
          {signal.engagements.length > 0 && (
            <div className="space-y-3">
              <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                Engagement History
              </h3>
              <div className="space-y-3">
                {signal.engagements.map((engagement) => (
                  <div
                    key={engagement.id}
                    className="flex items-start gap-3 border-l-2 border-[var(--border)] pl-3"
                  >
                    <div className="flex-1">
                      <div className="flex items-center gap-2 text-xs">
                        <span className="font-medium text-[var(--text-primary)]">
                          {engagement.action_type}
                        </span>
                        {engagement.performed_at && (
                          <span className="text-[var(--text-muted)]">
                            {timeAgo(engagement.performed_at)}
                          </span>
                        )}
                      </div>
                      {engagement.content && (
                        <p className="mt-1 text-xs text-[var(--text-secondary)]">
                          {engagement.content}
                        </p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Platform metadata */}
          {signal.platform_metadata &&
            Object.keys(signal.platform_metadata).length > 0 && (
              <div className="space-y-3">
                <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                  Platform Metadata
                </h3>
                <div className="rounded-lg border border-[var(--border)] bg-[var(--bg)] p-3">
                  <dl className="space-y-1.5 text-xs">
                    {Object.entries(signal.platform_metadata).map(
                      ([key, value]) => (
                        <div key={key} className="flex justify-between">
                          <dt className="text-[var(--text-muted)]">{key}</dt>
                          <dd className="font-medium text-[var(--text-primary)]">
                            {String(value)}
                          </dd>
                        </div>
                      )
                    )}
                  </dl>
                </div>
              </div>
            )}
        </div>

        {/* Footer */}
        {onGenerateOutreach && (
          <div className="border-t border-[var(--border)] p-4">
            <button
              onClick={() => onGenerateOutreach(signal.signal_id)}
              className="flex w-full items-center justify-center gap-2 rounded-lg bg-emerald-600 px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-emerald-700"
            >
              <Send size={16} />
              Generate Outreach
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
