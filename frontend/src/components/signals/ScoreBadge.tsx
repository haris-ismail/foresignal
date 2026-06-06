interface ScoreBadgeProps {
  score: number;
}

export function ScoreBadge({ score }: ScoreBadgeProps) {
  const rounded = Math.round(score);

  let bgColor: string;
  let textColor: string;

  if (rounded >= 70) {
    bgColor = "#059669";
    textColor = "#ffffff";
  } else if (rounded >= 40) {
    bgColor = "#D97706";
    textColor = "#ffffff";
  } else {
    bgColor = "#64748B";
    textColor = "#ffffff";
  }

  return (
    <span
      className="inline-flex items-center justify-center rounded-full px-2.5 py-0.5 text-xs font-semibold leading-5"
      style={{ backgroundColor: bgColor, color: textColor }}
    >
      {rounded}
    </span>
  );
}
