import { useState, useCallback } from "react";
import {
  Check,
  X,
  Pencil,
  Send,
  MessageSquare,
  Mail,
  ExternalLink,
  Shield,
  ShieldAlert,
} from "lucide-react";
import { ScoreBadge } from "@/components/signals/ScoreBadge";
import { MessageEditor } from "./MessageEditor";
import type { EngagementResponse, GuardrailSnapshot } from "@/api/engagement";

function GuardrailPanel({ snapshot }: { snapshot: GuardrailSnapshot }) {
  const passed = snapshot.passed;
  const Icon = passed ? Shield : ShieldAlert;
  const containerColor = passed
    ? "border-emerald-200 bg-emerald-50 text-emerald-700 dark:border-emerald-500/20 dark:bg-emerald-500/10 dark:text-emerald-300"
    : "border-amber-200 bg-amber-50 text-amber-700 dark:border-amber-500/20 dark:bg-amber-500/10 dark:text-amber-300";

  return (
    <div className={`border-t px-5 py-3 text-xs ${containerColor}`}>
      <div className="flex items-center gap-2">
        <Icon size={14} />
        <span className="font-semibold">
          Guardrail: {passed ? "Passed" : "Blocked"}
        </span>
        {snapshot.eval_score !== null && snapshot.eval_score !== undefined && (
          <span className="rounded bg-black/5 px-1.5 py-0.5 font-mono dark:bg-white/10">
            score {snapshot.eval_score.toFixed(2)}
          </span>
        )}
        <span className="rounded bg-black/5 px-1.5 py-0.5 dark:bg-white/10">
          citation: {snapshot.citation_detected ? "yes" : "no"}
        </span>
        <span className="rounded bg-black/5 px-1.5 py-0.5 dark:bg-white/10">
          {snapshot.braintrust_configured ? "braintrust" : "local rubric"}
        </span>
      </div>
      {snapshot.rubric && (
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 font-mono">
          {Object.entries(snapshot.rubric).map(([key, value]) => (
            <span key={key}>
              {key}: <strong>{Number(value).toFixed(2)}</strong>
            </span>
          ))}
        </div>
      )}
      {snapshot.citation_required && (
        <p className="mt-2 italic opacity-80">
          Required citation: "{snapshot.citation_required}"
        </p>
      )}
    </div>
  );
}

interface ApprovalCardProps {
  engagement: EngagementResponse;
  onApprove: (id: string, contentFinal?: string) => void;
  onReject: (id: string, reason?: string) => void;
  isApproving?: boolean;
  isRejecting?: boolean;
}

function PlatformBadge({ platform }: { platform: string | null }) {
  if (platform === "reddit") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-[#FF4500]/10 px-2 py-0.5 text-xs font-medium text-[#FF4500]">
        <svg viewBox="0 0 24 24" fill="#FF4500" className="h-3 w-3">
          <path d="M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.744c.688 0 1.25.561 1.25 1.249a1.25 1.25 0 0 1-2.498.056l-2.597-.547-.8 3.747c1.824.07 3.48.632 4.674 1.488.308-.309.73-.491 1.207-.491.968 0 1.754.786 1.754 1.754 0 .716-.435 1.333-1.01 1.614a3.111 3.111 0 0 1 .042.52c0 2.694-3.13 4.87-7.004 4.87-3.874 0-7.004-2.176-7.004-4.87 0-.183.015-.366.043-.534A1.748 1.748 0 0 1 4.028 12c0-.968.786-1.754 1.754-1.754.463 0 .898.196 1.207.49 1.207-.883 2.878-1.43 4.744-1.487l.885-4.182a.342.342 0 0 1 .14-.197.35.35 0 0 1 .238-.042l2.906.617a1.214 1.214 0 0 1 1.108-.701zM9.25 12C8.561 12 8 12.562 8 13.25c0 .687.561 1.248 1.25 1.248.687 0 1.248-.561 1.248-1.249 0-.688-.561-1.249-1.249-1.249zm5.5 0c-.687 0-1.248.561-1.248 1.25 0 .687.561 1.248 1.249 1.248.688 0 1.249-.561 1.249-1.249 0-.687-.562-1.249-1.25-1.249zm-5.466 3.99a.327.327 0 0 0-.231.094.33.33 0 0 0 0 .463c.842.842 2.484.913 2.961.913.477 0 2.105-.056 2.961-.913a.361.361 0 0 0 .029-.463.33.33 0 0 0-.464 0c-.547.533-1.684.73-2.512.73-.828 0-1.979-.196-2.512-.73a.326.326 0 0 0-.232-.095z" />
        </svg>
        Reddit
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-[#0A66C2]/10 px-2 py-0.5 text-xs font-medium text-[#0A66C2]">
      <svg viewBox="0 0 24 24" fill="#0A66C2" className="h-3 w-3">
        <path d="M20.447 20.452h-3.554v-5.569c0-1.328-.027-3.037-1.852-3.037-1.853 0-2.136 1.445-2.136 2.939v5.667H9.351V9h3.414v1.561h.046c.477-.9 1.637-1.85 3.37-1.85 3.601 0 4.267 2.37 4.267 5.455v6.286zM5.337 7.433a2.062 2.062 0 0 1-2.063-2.065 2.064 2.064 0 1 1 2.063 2.065zm1.782 13.019H3.555V9h3.564v11.452zM22.225 0H1.771C.792 0 0 .774 0 1.729v20.542C0 23.227.792 24 1.771 24h20.451C23.2 24 24 23.227 24 22.271V1.729C24 .774 23.2 0 22.222 0h.003z" />
      </svg>
      LinkedIn
    </span>
  );
}

function ActionTypeBadge({ actionType }: { actionType: string }) {
  if (actionType === "dm") {
    return (
      <span className="inline-flex items-center gap-1 rounded-md bg-purple-500/10 px-2 py-0.5 text-xs font-medium text-purple-600">
        <Mail size={10} />
        Direct Message
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 rounded-md bg-sky-500/10 px-2 py-0.5 text-xs font-medium text-sky-600">
      <MessageSquare size={10} />
      Comment
    </span>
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

export function ApprovalCard({
  engagement,
  onApprove,
  onReject,
  isApproving = false,
  isRejecting = false,
}: ApprovalCardProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [editedContent, setEditedContent] = useState(
    engagement.content_generated || ""
  );

  const handleApprove = useCallback(() => {
    if (isEditing) {
      onApprove(engagement.engagement_id, editedContent);
    } else {
      onApprove(engagement.engagement_id);
    }
  }, [engagement.engagement_id, isEditing, editedContent, onApprove]);

  const handleReject = useCallback(() => {
    onReject(engagement.engagement_id);
  }, [engagement.engagement_id, onReject]);

  const handleStartEdit = useCallback(() => {
    setIsEditing(true);
    setEditedContent(engagement.content_generated || "");
  }, [engagement.content_generated]);

  const handleCancelEdit = useCallback(() => {
    setIsEditing(false);
    setEditedContent(engagement.content_generated || "");
  }, [engagement.content_generated]);

  // Estimate quality score from content length and structure
  const estimatedQuality = engagement.signal_score
    ? Math.min(100, Math.max(20, engagement.signal_score * 0.8 + 20))
    : 60;

  return (
    <div className="overflow-hidden rounded-xl border border-[var(--border)] bg-[var(--card)] shadow-sm transition-shadow hover:shadow-md">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[var(--border)] px-5 py-3">
        <div className="flex items-center gap-2">
          <PlatformBadge platform={engagement.signal_platform} />
          <ActionTypeBadge actionType={engagement.action_type} />
          {engagement.signal_score != null && (
            <ScoreBadge score={engagement.signal_score} />
          )}
        </div>
        <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
          <span>{timeAgo(engagement.created_at)}</span>
          {engagement.signal_url && (
            <a
              href={engagement.signal_url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1 text-[var(--primary)] hover:underline"
            >
              <ExternalLink size={12} />
              Source
            </a>
          )}
        </div>
      </div>

      {/* Body: two-column layout */}
      <div className="flex flex-col gap-0 lg:flex-row">
        {/* LEFT: Original signal (40%) */}
        <div className="border-b border-[var(--border)] p-5 lg:w-[40%] lg:border-b-0 lg:border-r">
          <div className="mb-2 flex items-center justify-between">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              Original Signal
            </h4>
            {engagement.signal_author_handle && (
              <span className="text-xs font-medium text-[var(--text-secondary)]">
                @{engagement.signal_author_handle}
              </span>
            )}
          </div>
          <div className="max-h-[240px] overflow-y-auto">
            <p className="text-sm leading-relaxed text-[var(--text-primary)]">
              {engagement.signal_content || "No signal content available"}
            </p>
          </div>
        </div>

        {/* RIGHT: AI-generated message (60%) */}
        <div className="flex-1 p-5">
          <div className="mb-2 flex items-center justify-between">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
              {isEditing ? "Edit Message" : "AI-Generated Message"}
            </h4>
            {!isEditing && (
              <button
                onClick={handleStartEdit}
                className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
              >
                <Pencil size={12} />
                Edit
              </button>
            )}
            {isEditing && (
              <button
                onClick={handleCancelEdit}
                className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-[var(--text-muted)] transition-colors hover:bg-[var(--bg)] hover:text-[var(--text-primary)]"
              >
                Cancel
              </button>
            )}
          </div>

          <MessageEditor
            value={isEditing ? editedContent : (engagement.content_generated || "")}
            onChange={setEditedContent}
            qualityScore={estimatedQuality}
            readOnly={!isEditing}
          />
        </div>
      </div>

      {engagement.guardrail_snapshot && (
        <GuardrailPanel snapshot={engagement.guardrail_snapshot} />
      )}

      {/* Action buttons */}
      <div className="flex items-center justify-between border-t border-[var(--border)] px-5 py-3">
        <div className="flex items-center gap-2 text-[10px] text-[var(--text-muted)]">
          <span className="rounded bg-[var(--bg)] px-1.5 py-0.5 font-mono">A</span>
          <span>Approve</span>
          <span className="ml-2 rounded bg-[var(--bg)] px-1.5 py-0.5 font-mono">E</span>
          <span>Edit</span>
          <span className="ml-2 rounded bg-[var(--bg)] px-1.5 py-0.5 font-mono">R</span>
          <span>Reject</span>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleReject}
            disabled={isRejecting || isApproving}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-xs font-semibold text-red-600 transition-colors hover:bg-red-100 disabled:opacity-50 dark:border-red-500/20 dark:bg-red-500/10 dark:hover:bg-red-500/20"
          >
            <X size={14} />
            {isRejecting ? "Rejecting..." : "Reject"}
          </button>

          {isEditing ? (
            <button
              onClick={handleApprove}
              disabled={isApproving || isRejecting || !editedContent.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[var(--primary)] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[var(--primary-dark)] disabled:opacity-50"
            >
              <Send size={14} />
              {isApproving ? "Saving..." : "Edit & Approve"}
            </button>
          ) : (
            <button
              onClick={handleApprove}
              disabled={isApproving || isRejecting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-emerald-700 disabled:opacity-50"
            >
              <Check size={14} />
              {isApproving ? "Approving..." : "Approve & Queue"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
