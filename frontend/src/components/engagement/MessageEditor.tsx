import { useRef, useEffect, useCallback } from "react";

interface MessageEditorProps {
  value: string;
  onChange: (value: string) => void;
  qualityScore: number | null;
  readOnly?: boolean;
  placeholder?: string;
}

function getQualityColor(score: number): string {
  if (score >= 75) return "#059669";
  if (score >= 50) return "#D97706";
  if (score >= 25) return "#F59E0B";
  return "#EF4444";
}

function getQualityLabel(score: number): string {
  if (score >= 75) return "Excellent";
  if (score >= 50) return "Good";
  if (score >= 25) return "Fair";
  return "Needs Improvement";
}

export function MessageEditor({
  value,
  onChange,
  qualityScore,
  readOnly = false,
  placeholder = "AI-generated message will appear here...",
}: MessageEditorProps) {
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const adjustHeight = useCallback(() => {
    const textarea = textareaRef.current;
    if (textarea) {
      textarea.style.height = "auto";
      textarea.style.height = `${Math.max(160, textarea.scrollHeight)}px`;
    }
  }, []);

  useEffect(() => {
    adjustHeight();
  }, [value, adjustHeight]);

  const charCount = value.length;
  const wordCount = value.trim() ? value.trim().split(/\s+/).length : 0;
  const qualityPct = qualityScore != null ? Math.min(100, Math.max(0, qualityScore)) : 0;
  const qualityColor = qualityScore != null ? getQualityColor(qualityScore) : "#94A3B8";
  const qualityLabel = qualityScore != null ? getQualityLabel(qualityScore) : "N/A";

  return (
    <div className="flex flex-col gap-2">
      <textarea
        ref={textareaRef}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        readOnly={readOnly}
        placeholder={placeholder}
        className={`w-full resize-none rounded-lg border border-[var(--border)] bg-[var(--bg)] p-3 text-sm leading-relaxed text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--primary)] focus:outline-none focus:ring-1 focus:ring-[var(--primary)]/30 ${
          readOnly ? "cursor-default opacity-80" : ""
        }`}
        style={{ minHeight: "160px" }}
      />

      {/* Quality indicator bar */}
      <div className="flex items-center gap-3">
        <div className="flex-1">
          <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--border)]">
            <div
              className="h-full rounded-full transition-all duration-500 ease-out"
              style={{
                width: `${qualityPct}%`,
                backgroundColor: qualityColor,
              }}
            />
          </div>
        </div>
        {qualityScore != null && (
          <span
            className="shrink-0 text-xs font-semibold"
            style={{ color: qualityColor }}
          >
            {Math.round(qualityScore)} - {qualityLabel}
          </span>
        )}
      </div>

      {/* Counts */}
      <div className="flex items-center justify-end gap-3 text-[10px] text-[var(--text-muted)]">
        <span>{wordCount} words</span>
        <span>{charCount} chars</span>
      </div>
    </div>
  );
}
