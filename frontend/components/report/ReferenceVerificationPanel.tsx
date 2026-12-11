"use client";

import { useState } from "react";
import { useI18n } from "@/lib/i18n";
import type { RefRecord, RefRow, RefStatus, ReferenceVerification } from "@/lib/types";

const STATUS_ORDER: RefStatus[] = ["verified", "minor_mismatch", "doi_missing", "not_found", "not_checked"];

// Icon and label always travel with the colour, so the result never depends on colour alone.
const STATUS_STYLE: Record<RefStatus, { icon: string; cls: string }> = {
  verified: { icon: "✓", cls: "bg-emerald-100 text-emerald-800" },
  minor_mismatch: { icon: "≈", cls: "bg-amber-100 text-amber-800" },
  doi_missing: { icon: "+", cls: "bg-sky-100 text-sky-800" },
  not_found: { icon: "?", cls: "bg-orange-100 text-orange-800" },
  not_checked: { icon: "–", cls: "bg-stone-100 text-stone-600" },
};

type Filter = RefStatus | "all" | "notices";

function RefStatusChip({ status, label }: { status: RefStatus; label: string }) {
  const s = STATUS_STYLE[status];
  return (
    <span className={`chip gap-1 ${s.cls}`}>
      <span aria-hidden="true">{s.icon}</span>
      <span>{label}</span>
    </span>
  );
}

function day(iso: string | null): string {
  return iso ? iso.slice(0, 10) : "";
}

function RecordLine({ rec, heading }: { rec: RefRecord; heading: string }) {
  const { t } = useI18n();
  const authors = rec.authors.join(", ") + (rec.more_authors ? " et al." : "");
  return (
    <div className="text-xs text-stone-600">
      <span className="font-medium text-stone-700">{heading}: </span>
      {authors && <span>{authors.endsWith(".") ? `${authors} ` : `${authors}. `}</span>}
      {rec.title && <span>{rec.title}</span>}
      {rec.year && <span> ({rec.year})</span>}
      {rec.container && <span>. {rec.container}</span>}
      {rec.doi_url && (
        <>
          {". "}
          <a className="text-accent underline" href={rec.doi_url} target="_blank" rel="noreferrer">
            {rec.doi}
          </a>
        </>
      )}
      {rec.record_url && rec.record_url !== rec.doi_url && (
        <>
          {" · "}
          <a className="text-accent underline" href={rec.record_url} target="_blank" rel="noreferrer">
            {t("refs.record_link", { source: rec.source_label ?? rec.source })}
          </a>
        </>
      )}
      {rec.retrieved_at && <span> · {t("refs.retrieved", { date: day(rec.retrieved_at) })}</span>}
    </div>
  );
}

function Details({ row }: { row: RefRow }) {
  const { t } = useI18n();
  const source = row.record?.source_label ?? "";
  return (
    <div className="space-y-1.5">
      {row.retraction && (
        <div className={`rounded px-2 py-1 text-xs ${row.retraction.status === "corrected" ? "bg-stone-100" : "bg-red-50 text-red-900"}`}>
          <p className="font-semibold">
            <span aria-hidden="true">! </span>
            {row.retraction.status_label}
          </p>
          <ul>
            {row.retraction.notices.map((n, i) => (
              <li key={i}>
                {n.label}
                {n.date && `, ${n.date}`}
                {n.notice_url && (
                  <>
                    {", "}
                    <a className="underline" href={n.notice_url} target="_blank" rel="noreferrer">
                      {n.notice_doi}
                    </a>
                  </>
                )}
                {n.source_label && ` (${t("refs.via", { source: n.source_label })})`}
              </li>
            ))}
          </ul>
        </div>
      )}
      {row.differences.length > 0 && (
        <ul className="text-xs text-stone-700">
          {row.differences.map((d) => (
            <li key={d.field}>
              <span className="font-medium">{d.field_label}:</span>{" "}
              {t("refs.difference", { reference: d.reference ?? "-", database: d.database ?? "-", source })}
            </li>
          ))}
        </ul>
      )}
      {row.doi_problem_label && <p className="text-xs text-stone-700">{row.doi_problem_label}</p>}
      {row.suggested_doi && row.suggested_doi_url && (
        <p className="text-xs text-stone-700">
          {t("refs.doi_found", { source })}{" "}
          <a className="text-accent underline" href={row.suggested_doi_url} target="_blank" rel="noreferrer">
            {row.suggested_doi}
          </a>
          . {t("refs.doi_confirm")}
        </p>
      )}
      {row.record && <RecordLine rec={row.record} heading={t("refs.record_heading", { source })} />}
      {row.closest && <RecordLine rec={row.closest} heading={t("refs.closest")} />}
    </div>
  );
}

/** B2 to B4: every reference with its Crossref or OpenAlex result, filterable by result. */
export function ReferenceVerificationPanel({ data }: { data: ReferenceVerification }) {
  const { t } = useI18n();
  const [filter, setFilter] = useState<Filter>("all");
  if (!data.available) {
    return (
      <section className="card">
        <h2 className="mb-2 text-lg font-semibold">{data.title}</h2>
        <p className="text-sm text-stone-600">{data.reason}</p>
      </section>
    );
  }
  const serious = (data.retractions.retracted ?? 0) + (data.retractions.expression_of_concern ?? 0);
  const withNotices = data.rows.filter((r) => r.retraction).length;
  const rows = data.rows.filter((r) =>
    filter === "all" ? true : filter === "notices" ? r.retraction !== null : r.status === filter,
  );
  const button = (key: Filter, label: string, count: number) => (
    <button
      key={key}
      type="button"
      aria-pressed={filter === key}
      onClick={() => setFilter(key)}
      className={`rounded-md border px-2.5 py-1 text-xs ${
        filter === key ? "border-accent bg-accent-soft text-ink" : "border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
      }`}
    >
      {key !== "all" && key !== "notices" && <span aria-hidden="true">{STATUS_STYLE[key].icon} </span>}
      {label} <span className="tabular-nums text-stone-500">({count})</span>
    </button>
  );
  return (
    <section className="card">
      <h2 className="mb-1 text-lg font-semibold">{data.title}</h2>
      <p className="mb-3 text-xs text-stone-600">{data.intro}</p>
      {serious > 0 && (
        <div className="mb-3 flex flex-wrap items-center gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-900">
          <span>
            <span aria-hidden="true">! </span>
            {t(serious === 1 ? "refs.retraction_alert_one" : "refs.retraction_alert_other", { n: serious })}
          </span>
          <button type="button" className="underline" onClick={() => setFilter("notices")}>
            {t("refs.show_these")}
          </button>
        </div>
      )}
      <div className="mb-3 flex flex-wrap gap-1.5" role="group" aria-label={t("refs.filter_label")}>
        {button("all", t("refs.filter_all"), data.rows.length)}
        {STATUS_ORDER.map((s) => button(s, data.status_labels[s], data.counts[s] ?? 0))}
        {withNotices > 0 && button("notices", t("refs.filter_notices"), withNotices)}
      </div>
      <div className="hidden border-b border-stone-200 pb-1.5 text-xs font-medium text-stone-600 md:grid md:grid-cols-[2rem_minmax(0,1fr)_11rem_minmax(0,1.25fr)] md:gap-3">
        <span>#</span>
        <span>{t("refs.col_reference")}</span>
        <span>{t("refs.col_result")}</span>
        <span>{t("refs.col_details")}</span>
      </div>
      <ol>
        {rows.map((r) => (
          <li
            key={r.ref_index}
            className="grid grid-cols-[2rem_minmax(0,1fr)] gap-x-3 gap-y-2 border-b border-stone-100 py-2.5 md:grid-cols-[2rem_minmax(0,1fr)_11rem_minmax(0,1.25fr)]"
          >
            <span className="text-xs tabular-nums text-stone-500">{r.number}</span>
            <p className="text-xs leading-relaxed break-words">{r.reference ?? t("refs.text_unavailable")}</p>
            <div className="col-start-2 md:col-start-auto">
              <div className="flex flex-wrap gap-1">
                <RefStatusChip status={r.status} label={r.status_label} />
                {r.retraction && r.retraction.status !== "corrected" && (
                  <span className="chip gap-1 bg-red-100 text-red-800">
                    <span aria-hidden="true">!</span>
                    <span>{r.retraction.status_label}</span>
                  </span>
                )}
              </div>
              <p className="mt-1 text-xs text-stone-600">{r.summary}</p>
            </div>
            <div className="col-start-2 min-w-0 break-words md:col-start-auto">
              <Details row={r} />
            </div>
          </li>
        ))}
      </ol>
      {rows.length === 0 && <p className="py-3 text-sm text-stone-600">{t("refs.no_rows")}</p>}
    </section>
  );
}
