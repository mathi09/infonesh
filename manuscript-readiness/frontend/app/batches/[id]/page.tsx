"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { use, useEffect, useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { languageName } from "@/lib/languages";
import { SeverityChip, StatusChip, Tag } from "@/components/Chips";
import type { Batch, BatchJournal } from "@/lib/types";

const SEVERITIES = ["Critical", "Major", "Minor", "Suggestion"] as const;

/** Batch results: progress per manuscript, then one comparison per journal and the issues the manuscripts share. */
export default function BatchPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { t, locale } = useI18n();
  const router = useRouter();
  const [batch, setBatch] = useState<Batch | null>(null);
  const [journal, setJournal] = useState(0);
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let alive = true;
    const poll = async () => {
      try {
        const b = await api.get<Batch>(`/api/batches/${id}`);
        if (!alive) return;
        setBatch(b);
        if (b.status === "running") timer = setTimeout(poll, 3000);
      } catch (e) {
        if (alive) setError(errorText(e, locale));
      }
    };
    poll();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, [id, locale]);

  async function remove() {
    if (!window.confirm(t("batch.delete_confirm"))) return;
    setDeleting(true);
    try {
      await api.del(`/api/batches/${id}`);
      router.push("/batches");
    } catch (e) {
      setError(errorText(e, locale));
      setDeleting(false);
    }
  }

  if (error) return <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>;
  if (!batch) return <p className="text-stone-500">{t("common.loading")}</p>;

  const current: BatchJournal | undefined = batch.journals[journal];
  return (
    <div className="space-y-5">
      <Link className="text-sm text-accent underline" href="/batches">
        {t("batch.back_to_list")}
      </Link>
      <div className="flex flex-wrap items-center gap-3">
        <div>
          <h1 className="text-2xl font-semibold">{batch.name}</h1>
          <p className="text-sm text-stone-600">
            {formatDate(batch.created_at, locale)} · {t("batch.count", { n: batch.total })} · {t("review.report_language")}:{" "}
            {languageName(batch.report_language)}
          </p>
        </div>
        <span className={`chip ${batch.status === "done" ? "bg-emerald-100 text-emerald-800" : "bg-sky-100 text-sky-800"}`}>
          {t("batch.finished_of", { done: batch.finished, total: batch.total })}
        </span>
        <div className="ms-auto flex flex-wrap gap-2">
          <a className="btn-quiet" href={`/api/batches/${id}/export.xlsx?lang=${batch.report_language}`}>
            {t("batch.export_xlsx")}
          </a>
          <button className="btn-quiet text-red-700" disabled={deleting} onClick={remove}>
            {t("batch.delete")}
          </button>
        </div>
      </div>

      <section className="card space-y-3">
        <h2 className="text-lg font-semibold">{t("batch.manuscripts")}</h2>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-start text-sm">
            <thead className="border-b border-stone-200 text-xs uppercase text-stone-500">
              <tr>
                <th className="py-2 pe-3">{t("batch.col_manuscript")}</th>
                <th className="py-2 pe-3">{t("review.article_type")}</th>
                <th className="py-2 pe-3">{t("batch.col_words")}</th>
                <th className="py-2 pe-3">{t("batch.col_status")}</th>
                <th className="py-2">{t("batch.col_report")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 align-top">
              {batch.manuscripts.map((m) => (
                <tr key={m.run_id}>
                  <td className="py-2 pe-3">
                    <p className="font-medium">{m.label}</p>
                    <p className="text-xs text-stone-500">
                      {m.deleted ? t("batch.file_deleted") : m.filename} · {t(`batch.file_type.${m.file_type}`)} ·{" "}
                      {languageName(m.language)}
                    </p>
                  </td>
                  <td className="py-2 pe-3">{m.article_type_label}</td>
                  <td className="py-2 pe-3 tabular-nums">{m.word_count?.toLocaleString() ?? "–"}</td>
                  <td className="py-2 pe-3">
                    <StatusChip status={m.status} label={m.status_label} />
                    {(m.status === "queued" || m.status === "running") && (
                      <div
                        className="mt-1 h-1.5 w-32 overflow-hidden rounded bg-stone-200"
                        role="progressbar"
                        aria-valuemin={0}
                        aria-valuemax={100}
                        aria-valuenow={m.progress}
                        aria-label={m.label}
                      >
                        <div className="h-full bg-accent" style={{ width: `${m.progress}%` }} />
                      </div>
                    )}
                    {m.error && <p className="mt-1 text-xs text-red-700">{m.error}</p>}
                  </td>
                  <td className="py-2">
                    <Link className="text-accent underline" href={`/runs/${m.run_id}`}>
                      {t("batch.open_report")}
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {batch.journals.length > 1 && (
        <div className="flex flex-wrap gap-2" role="tablist" aria-label={t("batch.journals")}>
          {batch.journals.map((j, i) => (
            <button
              key={j.position}
              role="tab"
              aria-selected={i === journal}
              className={i === journal ? "btn" : "btn-quiet"}
              onClick={() => setJournal(i)}
            >
              {j.journal_name ?? t("common.not_provided")}
            </button>
          ))}
        </div>
      )}

      {current && (
        <>
          <section className="card space-y-3">
            <div>
              <h2 className="text-lg font-semibold">{t("batch.comparison_title", { journal: current.journal_name ?? "" })}</h2>
              {batch.notices.map((n) => (
                <p key={n} className="mt-2 rounded bg-sky-50 p-3 text-sm text-sky-900" role="note">
                  {n}
                </p>
              ))}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[880px] text-start text-sm">
                <thead className="border-b border-stone-200 text-xs uppercase text-stone-500">
                  <tr>
                    <th className="py-2 pe-3">{t("batch.col_manuscript")}</th>
                    <th className="py-2 pe-3">{t("batch.col_score")}</th>
                    <th className="py-2 pe-3">{t("batch.col_fix_first")}</th>
                    {SEVERITIES.map((s) => (
                      <th key={s} className="py-2 pe-3">
                        {batch.severity_labels[s] ?? s}
                      </th>
                    ))}
                    <th className="py-2 pe-3">{t("batch.col_requirements")}</th>
                    {Object.entries(batch.category_labels).map(([c, label]) => (
                      <th key={c} className="py-2 pe-3">
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100 align-top tabular-nums">
                  {current.rows.map((r) => (
                    <tr key={r.run_id}>
                      <td className="py-2 pe-3">
                        <Link className="font-medium text-accent underline" href={`/runs/${r.run_id}`}>
                          {r.label}
                        </Link>
                        {r.status !== "done" && (
                          <p className="text-xs text-stone-500">{batch.manuscripts.find((m) => m.run_id === r.run_id)?.status_label}</p>
                        )}
                      </td>
                      <td className="py-2 pe-3 font-semibold">{r.overall_score ?? "–"}</td>
                      <td className={`py-2 pe-3 ${r.fix_before_submitting ? "font-semibold text-red-700" : ""}`}>
                        {r.fix_before_submitting ?? "–"}
                      </td>
                      {SEVERITIES.map((s) => (
                        <td key={s} className="py-2 pe-3">
                          {r.severity_counts?.[s] ?? "–"}
                        </td>
                      ))}
                      <td className="py-2 pe-3">
                        {r.compliance
                          ? t("batch.requirements_counts", { fail: r.compliance.fail ?? 0, check: r.compliance.check ?? 0 })
                          : "–"}
                      </td>
                      {Object.keys(batch.category_labels).map((c) => (
                        <td key={c} className="py-2 pe-3">
                          {r.categories[c] ?? "–"}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card space-y-3">
            <div>
              <h2 className="text-lg font-semibold">{t("batch.common_title")}</h2>
              <p className="text-sm text-stone-600">{t("batch.common_hint", { n: current.reviewed })}</p>
            </div>
            {current.common_issues.length === 0 ? (
              <p className="text-sm text-stone-600">{current.reviewed === 0 ? t("batch.none_reviewed") : t("batch.no_common")}</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-start text-sm">
                  <thead className="border-b border-stone-200 text-xs uppercase text-stone-500">
                    <tr>
                      <th className="py-2 pe-3">{t("batch.col_issue")}</th>
                      <th className="py-2 pe-3">{t("batch.col_severity")}</th>
                      <th className="py-2 pe-3">{t("batch.col_manuscripts_with")}</th>
                      <th className="py-2">{t("batch.col_occurrences")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-100 align-top">
                    {current.common_issues.map((c) => (
                      <tr key={c.rule_code}>
                        <td className="py-2 pe-3">
                          <p className="font-medium">{c.label}</p>
                          <p className="mt-1 flex flex-wrap gap-1 text-xs">
                            <Tag>{c.module_name}</Tag>
                            <Tag>{c.evidence_type}</Tag>
                          </p>
                        </td>
                        <td className="py-2 pe-3">
                          <SeverityChip severity={c.severity} label={c.severity_label} />
                        </td>
                        <td className="py-2 pe-3 tabular-nums">{t("batch.n_of_m", { n: c.manuscript_count, m: current.reviewed })}</td>
                        <td className="py-2 tabular-nums">{c.occurrences}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
