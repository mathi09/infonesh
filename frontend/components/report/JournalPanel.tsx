"use client";

import { formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Report } from "@/lib/types";
import { SourceRef } from "@/components/SourceRef";

const INDEX_TONE: Record<string, string> = {
  listed: "text-emerald-800",
  not_listed: "text-stone-700",
  not_checked: "text-stone-500",
  error: "text-red-700",
};

/** Journal identity, indexing and metrics with source and date, warnings, and the guideline pages used. */
export function JournalPanel({ journal }: { journal: Report["journal"] }) {
  const { t, locale } = useI18n();
  const np = t("common.not_provided");
  const row = (label: string, value: React.ReactNode) => (
    <div className="grid grid-cols-[160px_1fr] gap-2 py-1">
      <dt className="text-stone-500">{label}</dt>
      <dd className="min-w-0">{value ?? np}</dd>
    </div>
  );
  const when = (iso?: string | null) => (iso ? formatDate(iso, locale) : null);
  const oaSource = journal.provenance?.["open_access.is_oa"];
  return (
    <section className="card text-sm">
      <h2 className="mb-1 text-lg font-semibold">{journal.journal_name}</h2>
      {journal.stale_warning && <p className="mb-2 rounded bg-amber-50 p-2 text-amber-900">{journal.stale_warning}</p>}
      {journal.legitimacy_warnings.map((w) => (
        <p key={w.key + w.message} className="mb-2 rounded bg-red-50 p-2 text-red-800" role="alert">
          {w.message}
          {(w.source || w.retrieved_at) && (
            <span className="block text-xs text-red-700">{[w.source, when(w.retrieved_at)].filter(Boolean).join(", ")}</span>
          )}
        </p>
      ))}
      {journal.blocked_sites.length > 0 && (
        <p className="mb-2 rounded bg-amber-50 p-2 text-amber-900">{t("journal.blocked", { sites: journal.blocked_sites.join(", ") })}</p>
      )}
      <dl className="divide-y divide-stone-100">
        {row(t("report.publisher"), journal.publisher)}
        {row(t("report.issn"), `${journal.issn_print ?? np} / ${journal.issn_online ?? np}`)}
        {row(
          t("journal.homepage"),
          journal.homepage_url ? (
            <a className="break-all text-accent underline" href={journal.homepage_url} target="_blank" rel="noreferrer">
              {journal.homepage_url}
            </a>
          ) : null,
        )}
        {row(t("report.review_type"), journal.peer_review_type)}
        {row(t("report.reference_style"), journal.reference_style)}
        {row(
          t("report.indexing"),
          <ul className="space-y-0.5">
            {journal.indexing.map((i) => (
              <li key={i.index}>
                {i.label}: <span className={`font-medium ${INDEX_TONE[i.status] ?? ""}`}>{i.status_label}</span>
                {i.reason_label && <span className="text-xs text-stone-500"> ({i.reason_label})</span>}
                {(i.source || i.retrieved_at) && (
                  <span className="block text-xs text-stone-500">
                    {i.url ? (
                      <a className="underline" href={i.url} target="_blank" rel="noreferrer">
                        {i.source ?? i.url}
                      </a>
                    ) : (
                      i.source
                    )}
                    {i.retrieved_at && `, ${when(i.retrieved_at)}`}
                  </span>
                )}
              </li>
            ))}
          </ul>,
        )}
        {row(
          t("journal.metrics"),
          journal.metrics.length === 0 ? (
            <span className="text-stone-500">{t("journal.no_metrics")}</span>
          ) : (
            <ul>
              {journal.metrics.map((m) => (
                <li key={`${m.name}-${m.year}`}>
                  {m.name}: <strong>{String(m.value)}</strong> {m.year ? `(${m.year})` : ""}
                  <span className="block text-xs text-stone-500">{[m.source, when(m.retrieved_at)].filter(Boolean).join(", ")}</span>
                </li>
              ))}
            </ul>
          ),
        )}
        {row(
          t("report.open_access"),
          journal.open_access.is_oa === null ? (
            np
          ) : (
            <>
              {journal.open_access.is_oa ? t("common.yes") : t("common.no")}
              {oaSource && (
                <span className="block text-xs text-stone-500">
                  {oaSource.source_sentence} · <SourceRef url={oaSource.url} />
                  {oaSource.retrieved_at && `, ${when(oaSource.retrieved_at)}`}
                </span>
              )}
              {journal.open_access.apc_note && <span className="block text-xs text-stone-500">{journal.open_access.apc_note}</span>}
            </>
          ),
        )}
        {row(t("journal.connector"), journal.connector_status_label)}
        {row(t("report.source"), journal.source_label)}
        {row(
          t("journal.pages_used"),
          journal.source_pages.length === 0 ? null : (
            <ul className="space-y-0.5">
              {journal.source_pages.map((p, i) => (
                <li key={i}>
                  <SourceRef url={p.url} />
                  <span className="text-xs text-stone-500">
                    {" "}
                    ({t(`page_type.${p.page_type}`)}
                    {p.retrieved_at && `, ${t("journal.retrieved_on", { date: when(p.retrieved_at) ?? "" })}`})
                  </span>
                </li>
              ))}
            </ul>
          ),
        )}
        {row(t("report.last_verified"), [journal.last_verified_date, journal.verified_by].filter(Boolean).join(" · ") || null)}
        {row(t("report.profile_version"), journal.profile_version)}
        {journal.fields_marked_check_labels.length > 0 &&
          row(
            t("report.fields_check"),
            <ul className="list-disc pl-4 text-amber-900">
              {journal.fields_marked_check_labels.map((f) => (
                <li key={f}>{f}</li>
              ))}
            </ul>,
          )}
      </dl>
    </section>
  );
}
