"use client";

import { useI18n } from "@/lib/i18n";
import type { Report } from "@/lib/types";

function bar(score: number | null) {
  if (score === null) return "bg-stone-200";
  if (score >= 85) return "bg-emerald-500";
  if (score >= 65) return "bg-amber-500";
  return "bg-red-500";
}

export function ScorePanel({ score }: { score: Report["score"] }) {
  const { t } = useI18n();
  return (
    <section className="card grid gap-6 md:grid-cols-[200px_1fr]">
      <div className="text-center">
        <p className="text-sm font-medium text-stone-600">{t("report.score")}</p>
        <p className="font-serif text-6xl font-semibold text-accent">{score.overall ?? "–"}</p>
        <p className="text-xs text-stone-500">/ 100</p>
        <p className="mt-3 text-xs text-stone-500">{score.heuristic_notice}</p>
      </div>
      <div>
        <h2 className="mb-2 text-sm font-semibold text-stone-600">{t("report.categories")}</h2>
        <ul className="space-y-2">
          {score.categories.map((c) => (
            <li key={c.category} className="text-sm">
              <div className="flex justify-between">
                <span>
                  {c.label} <span className="text-xs text-stone-400">({t("report.weight", { w: c.weight })})</span>
                </span>
                <span className={c.score === null ? "text-xs text-stone-400" : "font-semibold"}>
                  {c.score === null ? c.status_label : c.score}
                </span>
              </div>
              <div className="mt-1 h-1.5 rounded bg-stone-100">
                <div className={`h-1.5 rounded ${bar(c.score)}`} style={{ width: `${c.score ?? 0}%` }} />
              </div>
            </li>
          ))}
        </ul>
        <details className="mt-3 text-sm">
          <summary className="cursor-pointer text-accent">{t("report.how_calculated")}</summary>
          <p className="mt-2 whitespace-pre-line text-stone-600">{score.explanation}</p>
        </details>
      </div>
    </section>
  );
}
