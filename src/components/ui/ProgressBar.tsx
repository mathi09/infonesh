import { cn } from "@/lib/cn";

export function ProgressBar({
  value,
  className,
  tone = "royal",
}: {
  value: number;
  className?: string;
  tone?: "royal" | "gold" | "success" | "warning" | "danger";
}) {
  const pct = Math.max(0, Math.min(100, value));
  const toneClass = {
    royal: "bg-royal-500",
    gold: "bg-gold-500",
    success: "bg-success-600",
    warning: "bg-warning-600",
    danger: "bg-danger-600",
  }[tone];

  return (
    <div className={cn("h-2 w-full rounded-full bg-slate-200 overflow-hidden", className)}>
      <div className={cn("h-full rounded-full transition-all", toneClass)} style={{ width: `${pct}%` }} />
    </div>
  );
}
