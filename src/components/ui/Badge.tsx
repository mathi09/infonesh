import { cn } from "@/lib/cn";
import type { HTMLAttributes } from "react";

type Tone = "navy" | "royal" | "gold" | "success" | "danger" | "warning" | "slate";

const toneClasses: Record<Tone, string> = {
  navy: "bg-navy-900 text-white",
  royal: "bg-royal-600/10 text-royal-600",
  gold: "bg-gold-500/15 text-gold-500",
  success: "bg-success-100 text-success-600",
  danger: "bg-danger-100 text-danger-600",
  warning: "bg-warning-100 text-warning-600",
  slate: "bg-slate-100 text-slate-600",
};

export function Badge({
  tone = "slate",
  className,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: Tone }) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium",
        toneClasses[tone],
        className
      )}
      {...props}
    />
  );
}
