"use client";

import { useI18n } from "@/lib/i18n";
import type { Progress } from "@/lib/types";
import { StatusChip } from "@/components/Chips";

export function ProgressList({ progress }: { progress: Progress[] }) {
  const { t } = useI18n();
  return (
    <ul className="grid gap-1 text-sm sm:grid-cols-2">
      {progress.map((p) => (
        <li key={p.module} className="flex items-center gap-2">
          <StatusChip status={p.status} label={p.status_label} />
          <span className={p.status === "not_available" ? "text-stone-400" : ""}>{p.name}</span>
          {p.total != null && p.total > 0 && (p.status === "running" || p.status === "done") ? (
            <span className="tabular-nums text-stone-500">{t("run.items_done", { done: p.done ?? 0, total: p.total })}</span>
          ) : (
            p.issues !== null && p.status === "done" && <span className="text-stone-400">({p.issues})</span>
          )}
          {p.error && <span className="text-red-700">{p.error}</span>}
        </li>
      ))}
    </ul>
  );
}
