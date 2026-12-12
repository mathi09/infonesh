"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, use, useCallback, useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { reportLanguages } from "@/lib/languages";
import { useMeta } from "@/components/Providers";
import type { Comparison, Report, RunSummary } from "@/lib/types";
import { ComparisonView } from "@/components/report/ComparisonView";
import { ProgressList } from "@/components/report/ProgressList";
import { ReportView } from "@/components/report/ReportView";

const COMPARE = "__compare";

export default function RunPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { t, locale } = useI18n();
  const meta = useMeta();
  const router = useRouter();
  const [run, setRun] = useState<RunSummary | null>(null);
  const [comparison, setComparison] = useState<Comparison | null>(null);
  const [rerunning, setRerunning] = useState(false);
  const [target, setTarget] = useState<string | null>(null);
  const [lang, setLang] = useState<string | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let alive = true;
    const poll = async () => {
      try {
        const r = await api.get<RunSummary>(`/api/runs/${id}`);
        if (!alive) return;
        setRun(r);
        setTarget((cur) => cur ?? (r.journals.length > 1 ? COMPARE : r.journals[0]?.target_id) ?? null);
        setLang((cur) => cur ?? r.report_language);
        if (r.status === "queued" || r.status === "running") timer = setTimeout(poll, 1500);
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

  const loadReport = useCallback(() => {
    if (!run || run.status !== "done" || !target || !lang) return;
    if (target === COMPARE) {
      api
        .get<Comparison>(`/api/runs/${id}/comparison?lang=${lang}`)
        .then(setComparison)
        .catch((e) => setError(errorText(e, locale)));
      return;
    }
    api
      .get<Report>(`/api/runs/${id}/report?target_id=${target}&lang=${lang}`)
      .then(setReport)
      .catch((e) => setError(errorText(e, locale)));
  }, [id, run, target, lang, locale]);

  useEffect(loadReport, [loadReport]);

  // After an issue is ignored, fixed or reopened: reload the report and the per-journal scores on the tabs.
  const onChange = useCallback(() => {
    loadReport();
    api
      .get<RunSummary>(`/api/runs/${id}`)
      .then(setRun)
      .catch(() => undefined);
  }, [id, loadReport]);

  async function rerun() {
    if (!window.confirm(`${t("run.rerun_confirm")}\n\n${meta?.notices.pre_run ?? ""}`)) return;
    setRerunning(true);
    try {
      const next = await api.post<RunSummary>(`/api/runs/${id}/rerun`, { notice_acknowledged: true });
      router.push(`/runs/${next.id}`);
    } catch (e) {
      setError(errorText(e, locale));
      setRerunning(false);
    }
  }

  if (error) return <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>;
  if (!run) return <p className="text-stone-500">{t("common.loading")}</p>;

  const finished = run.status === "done";
  return (
    <div className="space-y-5">
      {run.batch && (
        <Link className="text-sm text-accent underline" href={`/batches/${run.batch.id}`}>
          {t("batch.back_to_batch", { name: run.batch.name ?? t("batch.untitled") })}
        </Link>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">{t("run.title")}</h1>
        {run.batch?.label && <span className="chip bg-stone-100 text-stone-700">{run.batch.label}</span>}
        {run.manuscript_version_no > 1 && (
          <span className="chip bg-stone-100 text-stone-700">{t("run.version", { n: run.manuscript_version_no })}</span>
        )}
        {finished && (
          <>
            <label className="ms-auto flex items-center gap-2 text-sm">
              {t("run.report_language")}
              <select className="rounded border border-stone-300 px-2 py-1" value={lang ?? "en"} onChange={(e) => setLang(e.target.value)}>
                {reportLanguages(meta).map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.name}
                  </option>
                ))}
              </select>
            </label>
            <a className="btn-quiet" href={`/api/runs/${id}/export.json?lang=${lang}`}>
              {t("run.export_json")}
            </a>
            {run.previous_run_id && (
              <Link className="btn-quiet" href={`/compare?earlier=${run.previous_run_id}&later=${id}`}>
                {t("run.compare_previous")}
              </Link>
            )}
            {!run.content_purged && run.manuscript_file_type === "latex" && (
              <span className="text-sm text-stone-500">{t("run.cleaned_copy_latex")}</span>
            )}
            {!run.content_purged && run.manuscript_file_type !== "latex" && (
              <a className="btn-quiet" href={`/api/manuscripts/${run.manuscript_id}/cleaned`}>
                {t("run.cleaned_copy")}
              </a>
            )}
            {!run.content_purged && (
              <button className="btn-quiet" disabled={rerunning} onClick={rerun} title={t("run.rerun_hint")}>
                {t("run.rerun")}
              </button>
            )}
          </>
        )}
      </div>

      {run.content_purged && <p className="rounded bg-stone-100 p-3 text-sm">{t("run.purged")}</p>}
      {!finished && (
        <section className="card">
          <h2 className="mb-2 text-lg font-semibold">{t("run.progress")}</h2>
          <p className="mb-3 text-sm text-stone-600">{run.status === "failed" ? (run.error ?? t("run.failed")) : t("run.running")}</p>
          <ProgressList progress={run.progress} />
        </section>
      )}

      {finished && run.journals.length > 1 && (
        <div className="flex flex-wrap gap-2 border-b border-stone-200" role="tablist">
          {[{ target_id: COMPARE, journal_name: t("comparison.tab"), overall_score: null }, ...run.journals].map((j) => (
            <button
              key={j.target_id}
              role="tab"
              aria-selected={j.target_id === target}
              onClick={() => setTarget(j.target_id)}
              className={`-mb-px rounded-t-md border px-3 py-2 text-sm ${
                j.target_id === target ? "border-stone-200 border-b-white bg-white font-semibold" : "border-transparent text-stone-600"
              }`}
            >
              {j.journal_name} {j.overall_score !== null && <span className="ms-1 text-accent">{j.overall_score}</span>}
            </button>
          ))}
        </div>
      )}
      {finished && target && <Downloads run={run} target={target} lang={lang ?? run.report_language} />}
      {finished && target === COMPARE && comparison && <ComparisonView data={comparison} onOpen={setTarget} />}
      {finished && target !== COMPARE && report && <ReportView report={report} runId={id} onChange={onChange} />}
    </div>
  );
}

/** Report downloads for the journal tab that is open: Word and PDF report, and the manuscript with Word comments. */
function Downloads({ run, target, lang }: { run: RunSummary; target: string; lang: string }) {
  const { t } = useI18n();
  if (target === COMPARE) return <p className="text-sm text-stone-500">{t("run.choose_journal")}</p>;
  const q = `target_id=${target}&lang=${lang}`;
  let annotated: ReactNode;
  if (run.content_purged) annotated = <span className="text-sm text-stone-500">{t("run.annotated_deleted")}</span>;
  else if (run.manuscript_file_type === "latex") annotated = <span className="text-sm text-stone-500">{t("run.annotated_latex")}</span>;
  else if (run.manuscript_file_type === "pdf")
    annotated = (
      <a className="btn-quiet" href={`/api/runs/${run.id}/annotated.pdf?${q}`} title={t("run.export_annotated_pdf_hint")}>
        {t("run.export_annotated_pdf")}
      </a>
    );
  else
    annotated = (
      <a className="btn-quiet" href={`/api/runs/${run.id}/annotated.docx?${q}`} title={t("run.export_annotated_hint")}>
        {t("run.export_annotated")}
      </a>
    );
  return (
    <div className="flex flex-wrap items-center gap-2" aria-label={t("run.exports")}>
      <span className="text-sm font-medium text-stone-600">{t("run.exports")}:</span>
      <a className="btn-quiet" href={`/api/runs/${run.id}/report.docx?${q}`}>
        {t("run.export_report_docx")}
      </a>
      <a className="btn-quiet" href={`/api/runs/${run.id}/report.pdf?${q}`}>
        {t("run.export_report_pdf")}
      </a>
      {annotated}
    </div>
  );
}
