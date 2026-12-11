"use client";

import { useI18n } from "@/lib/i18n";
import type { Report } from "@/lib/types";

export function ReferenceStats({ stats }: { stats: NonNullable<Report["reference_stats"]> }) {
  const { t } = useI18n();
  const years = Object.entries(stats.year_histogram);
  const maxCount = Math.max(1, ...years.map(([, n]) => n));
  const pct = (v: number | null) => (v === null ? t("common.not_provided") : `${v}%`);
  return (
    <section className="card text-sm">
      <h2 className="mb-3 text-lg font-semibold">{t("report.references")}</h2>
      <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-1">
        <dt>{t("report.ref_total")}</dt>
        <dd className="font-semibold">{stats.total}</dd>
        {Object.entries(stats.recent).map(([n, r]) => (
          <div key={n} className="contents">
            <dt>{t("report.ref_recent", { from: r.from_year, to: r.to_year })}</dt>
            <dd>
              {r.count} ({pct(r.pct)})
            </dd>
          </div>
        ))}
        <dt>{t("report.ref_self")}</dt>
        <dd>{stats.self_citations ? `${stats.self_citations.count} (${pct(stats.self_citations.pct)})` : t("common.not_provided")}</dd>
        <dt>{t("report.ref_target")}</dt>
        <dd>{stats.target_journal_references ?? t("common.not_provided")}</dd>
      </dl>
      <h3 className="mt-4 mb-1 font-sans text-sm font-semibold text-stone-600">{t("report.ref_types")}</h3>
      <ul className="space-y-0.5">
        {Object.entries(stats.types).map(([k, v]) => (
          <li key={k} className="flex justify-between">
            <span>{t(`ref_types.${k}`)}</span>
            <span>
              {v.count} ({pct(v.pct)})
            </span>
          </li>
        ))}
      </ul>
      <h3 className="mt-4 mb-1 font-sans text-sm font-semibold text-stone-600">{t("report.ref_years")}</h3>
      <div className="flex h-24 items-end gap-0.5" role="img" aria-label={t("report.ref_years")}>
        {years.map(([y, n]) => (
          <div key={y} className="flex flex-1 flex-col items-center" title={`${y}: ${n}`}>
            <div className="w-full rounded-t bg-accent/70" style={{ height: `${(n / maxCount) * 80}px` }} />
          </div>
        ))}
      </div>
      <div className="flex justify-between text-xs text-stone-400">
        <span>{years[0]?.[0]}</span>
        <span>{years[years.length - 1]?.[0]}</span>
      </div>
    </section>
  );
}
