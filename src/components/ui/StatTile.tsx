import { cn } from "@/lib/cn";
import type { LucideIcon } from "lucide-react";
import { Card } from "./Card";

export function StatTile({
  label,
  value,
  sublabel,
  icon: Icon,
  tone = "royal",
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: LucideIcon;
  tone?: "royal" | "gold" | "success" | "warning" | "danger" | "navy";
}) {
  const toneClass = {
    royal: "text-royal-600 bg-royal-600/10",
    gold: "text-gold-500 bg-gold-500/15",
    success: "text-success-600 bg-success-100",
    warning: "text-warning-600 bg-warning-100",
    danger: "text-danger-600 bg-danger-100",
    navy: "text-navy-900 bg-navy-900/10",
  }[tone];

  return (
    <Card className="p-4">
      <div className="flex items-start justify-between">
        <div>
          <p className="text-xs font-medium text-slate-500">{label}</p>
          <p className="mt-1 text-2xl font-semibold text-navy-950">{value}</p>
          {sublabel ? <p className="mt-1 text-xs text-slate-500">{sublabel}</p> : null}
        </div>
        {Icon ? (
          <div className={cn("rounded-lg p-2", toneClass)}>
            <Icon className="h-5 w-5" />
          </div>
        ) : null}
      </div>
    </Card>
  );
}
