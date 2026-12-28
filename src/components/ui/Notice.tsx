import { cn } from "@/lib/cn";
import { ShieldAlert, Info, TriangleAlert } from "lucide-react";

export function Notice({
  tone = "info",
  children,
  className,
}: {
  tone?: "info" | "warning" | "verify";
  children: React.ReactNode;
  className?: string;
}) {
  const config = {
    info: { cls: "bg-royal-600/5 border-royal-600/20 text-royal-600", Icon: Info },
    warning: { cls: "bg-warning-100 border-warning-600/30 text-warning-600", Icon: TriangleAlert },
    verify: { cls: "bg-navy-900/5 border-navy-900/20 text-navy-900", Icon: ShieldAlert },
  }[tone];

  const Icon = config.Icon;

  return (
    <div className={cn("flex gap-2 rounded-lg border px-3 py-2.5 text-xs leading-relaxed", config.cls, className)}>
      <Icon className="h-4 w-4 shrink-0 mt-0.5" />
      <div>{children}</div>
    </div>
  );
}
