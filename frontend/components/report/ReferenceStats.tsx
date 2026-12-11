"use client";

import { useI18n } from "@/lib/i18n";
import type { ReferenceStatsData } from "@/lib/types";
import { TypeBars } from "./TypeBars";
import { YearChart } from "./YearChart";

function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-md border border-stone-200 px-3 py-2">
      <p className="text-xs text-stone-600">{label}</p>
      <p className="text-xl font-semibold text-ink">{value}</p>
      {note && <p className="text-xs text-stone-500">{note}</p>}
    </div>
  );
}

/** A7 reference statistics: headline figures, publication years and reference types. */
export function ReferenceStats({ stats }: { stats: ReferenceStatsData }) {
  const { t } = useI18n();
  const windows = Object.entries(stats.recent)
    .map(([n, w]) => ({ years: Number(n), ...w }))
    .sort((a, b) => b.years - a.years);
  const currentYear = stats.current_year ?? windows[0]?.to_year ?? new Date().getFullYear();
  const pct = (v: number | null) => (v === null ? t("common.not_provided") : `${v}%`);
  const source = stats.type_source;
  return (
    <section className="card">
      <h2 className="mb-3 text-lg font-semibold">{t("refs.stats_title")}</h2>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
        <Tile label={t("refs.total")} value={String(stats.total)} />
        {[...windows].reverse().map((w) => (
          <Tile
            key={w.years}
            label={t("refs.last_n_years_range", { n: w.years, from: w.from_year, to: w.to_year })}
            value={pct(w.pct)}
            note={t("refs.of_with_year", { count: w.count, n: stats.with_year })}
          />
        ))}
        <Tile
          label={t("refs.self")}
          value={stats.self_citations ? pct(stats.self_citations.pct) : t("common.not_provided")}
          note={stats.self_citations ? t("refs.of_all", { count: stats.self_citations.count }) : t("refs.self_hint")}
        />
        <Tile
          label={t("refs.target")}
          value={stats.target_journal_references === null ? t("common.not_provided") : String(stats.target_journal_references)}
          note={t("refs.target_note")}
        />
      </div>

      <h3 className="mt-5 mb-1 font-sans text-sm font-semibold text-stone-700">{t("refs.years_title")}</h3>
      <p className="mb-2 text-xs text-stone-600">{t("refs.years_desc")}</p>
      <YearChart histogram={stats.year_histogram} currentYear={currentYear} windows={windows} />

      <h3 className="mt-5 mb-1 font-sans text-sm font-semibold text-stone-700">{t("refs.types_title")}</h3>
      <p className="mb-2 text-xs text-stone-600">
        {source && source.database > 0
          ? t("refs.type_source", { db: source.database, total: stats.total })
          : t("refs.type_source_text")}
      </p>
      <TypeBars types={stats.types} />
    </section>
  );
}
