"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useCallback, useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { LOCALES, useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";
import { ConnectorJobView, useConnectorJob } from "@/components/journal/ConnectorJobView";
import { JournalSearch, type Connected } from "@/components/journal/JournalSearch";
import type { ConnectorJob, ConnectorStatus, Manuscript, ProfileSummary, RunSummary } from "@/lib/types";

/** One selected journal: its connection progress, and the manual route when the site could not be read. */
function SelectedJournal({
  profile,
  job,
  onRemove,
  onFinished,
  onRunning,
}: {
  profile: { id: string; name: string };
  job: ConnectorJob | null;
  onRemove: () => void;
  onFinished: () => void;
  onRunning: (id: string, running: boolean) => void;
}) {
  const { t } = useI18n();
  const { job: live } = useConnectorJob(job, onFinished);
  const running = Boolean(live && (live.status === "queued" || live.status === "running"));
  useEffect(() => onRunning(profile.id, running), [profile.id, running, onRunning]);
  const blocked = live?.outcome?.startsWith("not_accessible") || live?.status === "failed";
  return (
    <li className="rounded-md border border-stone-200 p-3 text-sm">
      <div className="flex flex-wrap items-center gap-2">
        <span className="flex-1 font-medium">{profile.name}</span>
        <Link href={`/profiles/${profile.id}`} className="text-accent underline" target="_blank">
          {t("review.open_profile")}
        </Link>
        <button className="btn-quiet" onClick={onRemove}>
          {t("review.remove")}
        </button>
      </div>
      {live && (
        <div className="mt-2">
          <ConnectorJobView job={live} compact />
        </div>
      )}
      {blocked && (
        <p className="mt-2 rounded bg-amber-50 p-2 text-amber-900">
          {t("review.could_not_access")}{" "}
          <Link href={`/profiles/${profile.id}`} className="font-medium underline" target="_blank">
            {t("review.manual_route")}
          </Link>
        </p>
      )}
    </li>
  );
}

function NewReview() {
  const { t, locale } = useI18n();
  const meta = useMeta();
  const router = useRouter();
  const versionOf = useSearchParams().get("version_of");

  const [ms, setMs] = useState<Manuscript | null>(null);
  const [uploading, setUploading] = useState(false);
  const [profiles, setProfiles] = useState<ProfileSummary[]>([]);
  const [chosen, setChosen] = useState<string[]>([]);
  const [names, setNames] = useState<Record<string, string>>({});
  const [jobs, setJobs] = useState<Record<string, ConnectorJob | null>>({});
  const [runningJobs, setRunningJobs] = useState<string[]>([]);
  const [status, setStatus] = useState<ConnectorStatus | null>(null);
  const [articleType, setArticleType] = useState("quantitative");
  const [reportLang, setReportLang] = useState<string>("");
  const [authors, setAuthors] = useState("");
  const [ack, setAck] = useState(false);
  const [labels, setLabels] = useState<Record<number, string>>({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadProfiles = useCallback(() => {
    api
      .get<ProfileSummary[]>("/api/profiles")
      .then(setProfiles)
      .catch((e) => setError(errorText(e, locale)));
  }, [locale]);

  useEffect(() => {
    loadProfiles();
    api
      .get<ConnectorStatus>("/api/journals/status")
      .then(setStatus)
      .catch(() => setStatus(null));
  }, [loadProfiles]);

  // A revised version starts from the settings of the latest finished review of the version it replaces.
  const [prefilled, setPrefilled] = useState(false);
  useEffect(() => {
    if (!versionOf) return;
    api
      .get<RunSummary[]>(`/api/runs?manuscript_id=${encodeURIComponent(versionOf)}`)
      .then((runs) => {
        const last = runs.find((r) => r.status === "done");
        if (!last) return;
        setNames((n) => ({ ...n, ...Object.fromEntries(last.journals.map((j) => [j.profile_id, j.journal_name])) }));
        setChosen(last.journals.map((j) => j.profile_id));
        setArticleType(last.article_type);
        setReportLang(last.report_language);
        setAuthors((last.author_names ?? []).join("\n"));
        setPrefilled(true);
      })
      .catch(() => undefined);
  }, [versionOf]);

  const onRunning = useCallback((id: string, running: boolean) => {
    setRunningJobs((r) => (running ? (r.includes(id) ? r : [...r, id]) : r.filter((x) => x !== id)));
  }, []);

  function select(id: string, name: string, job: ConnectorJob | null = null) {
    setNames((n) => ({ ...n, [id]: name }));
    setJobs((j) => ({ ...j, [id]: job ?? j[id] ?? null }));
    setChosen((c) => (c.includes(id) ? c : [...c, id]));
  }

  function onConnected(c: Connected) {
    select(c.profileId, c.journalName, c.job);
    loadProfiles();
  }

  async function onFile(file: File | undefined) {
    if (!file) return;
    setError(null);
    setUploading(true);
    const form = new FormData();
    form.append("file", file);
    if (versionOf) form.append("version_of", versionOf);
    try {
      const uploaded = await api.upload<Manuscript>("/api/manuscripts", form);
      const detail = await api.get<Manuscript>(`/api/manuscripts/${uploaded.id}`);
      setMs(detail);
      if (!prefilled) setReportLang(detail.language === "ms" ? "ms" : "en");
      setLabels({});
    } catch (e) {
      setError(errorText(e, locale));
    } finally {
      setUploading(false);
    }
  }

  async function applyLabels() {
    if (!ms) return;
    const overrides = Object.entries(labels).map(([par, kind]) => ({ par_index: Number(par), kind }));
    try {
      await api.put(`/api/manuscripts/${ms.id}/sections`, overrides);
      setMs(await api.get<Manuscript>(`/api/manuscripts/${ms.id}`));
      setLabels({});
    } catch (e) {
      setError(errorText(e, locale));
    }
  }

  function toggle(id: string) {
    setChosen((c) => (c.includes(id) ? c.filter((x) => x !== id) : [...c, id]));
  }

  const nameOf = (id: string) => names[id] ?? profiles.find((p) => p.id === id)?.journal_name ?? id;

  async function start() {
    const max = meta?.max_journals_per_run ?? 5;
    if (!ms) return setError(t("review.need_file"));
    if (chosen.length === 0) return setError(t("review.need_journal"));
    if (chosen.length > max) return setError(t("review.too_many", { max }));
    setBusy(true);
    setError(null);
    try {
      const run = await api.post<RunSummary>("/api/runs", {
        manuscript_id: ms.id,
        profile_ids: chosen,
        article_type: articleType,
        report_language: reportLang || null,
        author_names: authors
          .split("\n")
          .map((s) => s.trim())
          .filter(Boolean),
        notice_acknowledged: ack,
      });
      router.push(`/runs/${run.id}`);
    } catch (e) {
      setError(errorText(e, locale));
      setBusy(false);
    }
  }

  const sectionOptions = meta?.section_kinds ?? [];
  const labelOf = (kind: string) => sectionOptions.find((o) => o.value === kind)?.label ?? kind;
  const relabelOptions = (current: string) => {
    const opts = meta?.relabel_kinds ?? [];
    return opts.some((o) => o.value === current) ? opts : [{ value: current, label: labelOf(current) }, ...opts];
  };

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">{t("review.title")}</h1>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {prefilled && <p className="rounded bg-accent-soft p-3 text-sm text-ink">{t("review.new_version_prefill")}</p>}

      <section className="card space-y-3">
        <h2 className="text-lg font-semibold">{t("review.step_upload")}</h2>
        <p className="text-sm text-stone-600">{t("review.upload_hint", { mb: meta?.max_upload_mb ?? 20 })}</p>
        <label className="btn-quiet cursor-pointer">
          {t("review.choose_file")}
          <input type="file" accept=".docx,.pdf" className="hidden" onChange={(e) => onFile(e.target.files?.[0])} />
        </label>
        {uploading && <p className="text-sm text-stone-500">{t("review.uploading")}</p>}
        {ms?.structure && (
          <div className="rounded-md border border-stone-200 bg-stone-50 p-4 text-sm">
            <h3 className="font-semibold">{t("review.detected")}</h3>
            <p className="mt-1">
              <strong>{ms.structure.title}</strong>
            </p>
            <p className="text-stone-600">
              {t("review.language")}: {LOCALES.find((l) => l.code === ms.language)?.name ?? ms.language} · {ms.word_count.toLocaleString()}{" "}
              {t("common.words")}
            </p>
            <p className="mt-2 font-medium">{t("review.sections")}</p>
            <ul className="mt-1 flex flex-wrap gap-1">
              {ms.structure.sections.map((s, i) => (
                <li key={i} className="chip bg-white text-stone-700 ring-1 ring-stone-200">
                  {labelOf(s.kind)}
                </li>
              ))}
            </ul>
            {ms.headings && ms.headings.length > 0 && (
              <details className="mt-3">
                <summary className="cursor-pointer text-accent">{t("review.relabel")}</summary>
                <ul className="mt-2 space-y-1">
                  {ms.headings.map((h) => (
                    <li key={h.par_index} className="flex items-center gap-2">
                      <span className="w-1/2 truncate">{h.text}</span>
                      <select
                        className="rounded border border-stone-300 px-2 py-1"
                        value={labels[h.par_index] ?? h.kind}
                        onChange={(e) => setLabels({ ...labels, [h.par_index]: e.target.value })}
                      >
                        {relabelOptions(h.kind).map((o) => (
                          <option key={o.value} value={o.value}>
                            {o.label}
                          </option>
                        ))}
                      </select>
                    </li>
                  ))}
                </ul>
                <button className="btn-quiet mt-2" disabled={Object.keys(labels).length === 0} onClick={applyLabels}>
                  {t("review.apply_labels")}
                </button>
              </details>
            )}
          </div>
        )}
      </section>

      <section className="card space-y-4">
        <h2 className="text-lg font-semibold">{t("review.step_journals")}</h2>
        <p className="text-sm text-stone-600">{t("review.journals_hint", { max: meta?.max_journals_per_run ?? 5 })}</p>
        {status && !status.connector_configured && (
          <p className="rounded bg-amber-50 p-3 text-sm text-amber-900">{t("review.connector_off")}</p>
        )}
        {status?.connector_configured && !status.ai.available && (
          <p className="rounded bg-stone-100 p-3 text-sm text-stone-700">{t("review.ai_off")}</p>
        )}
        <JournalSearch disabled={!status?.connector_configured} onConnected={onConnected} onUseExisting={(id, name) => select(id, name)} />

        {chosen.length > 0 && (
          <div>
            <h3 className="mb-1 text-sm font-semibold">
              {t("review.selected", { n: chosen.length, max: meta?.max_journals_per_run ?? 5 })}
            </h3>
            <ul className="space-y-2">
              {chosen.map((id) => (
                <SelectedJournal
                  key={id}
                  profile={{ id, name: nameOf(id) }}
                  job={jobs[id] ?? null}
                  onRemove={() => {
                    toggle(id);
                    onRunning(id, false);
                  }}
                  onFinished={loadProfiles}
                  onRunning={onRunning}
                />
              ))}
            </ul>
          </div>
        )}

        <details open={profiles.length > 0 && profiles.length <= 8}>
          <summary className="cursor-pointer text-sm font-medium">{t("review.your_profiles", { n: profiles.length })}</summary>
          {profiles.length === 0 ? (
            <p className="mt-2 text-sm">
              {t("review.no_profiles")}{" "}
              <Link href="/profiles/new" className="text-accent underline">
                {t("review.create_profile")}
              </Link>
            </p>
          ) : (
            <ul className="mt-2 space-y-1">
              {profiles.map((p) => (
                <li key={p.id}>
                  <label className="flex flex-wrap items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={chosen.includes(p.id)}
                      onChange={() => (chosen.includes(p.id) ? toggle(p.id) : select(p.id, p.journal_name))}
                    />
                    <span className="font-medium">{p.journal_name}</span>
                    <span className="text-stone-500">{p.publisher}</span>
                    {p.connector_status && (
                      <span className="chip bg-stone-100 text-stone-600">{t(`connector.status.${p.connector_status}`)}</span>
                    )}
                    {p.stale && <span className="chip bg-amber-100 text-amber-800">{t("profiles.stale")}</span>}
                  </label>
                </li>
              ))}
            </ul>
          )}
        </details>
      </section>

      <section className="card grid gap-4 md:grid-cols-2">
        <h2 className="text-lg font-semibold md:col-span-2">{t("review.step_options")}</h2>
        <label>
          <span className="label">{t("review.article_type")}</span>
          <select className="input" value={articleType} onChange={(e) => setArticleType(e.target.value)}>
            {meta?.article_types.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="label">{t("review.report_language")}</span>
          <select className="input" value={reportLang} onChange={(e) => setReportLang(e.target.value)}>
            {LOCALES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.name}
              </option>
            ))}
          </select>
        </label>
        <label className="md:col-span-2">
          <span className="label">{t("review.author_names")}</span>
          <textarea className="input h-20" value={authors} onChange={(e) => setAuthors(e.target.value)} />
          <span className="text-xs text-stone-500">{t("review.author_names_hint")}</span>
        </label>
      </section>

      <section className="card space-y-3 border-accent/40">
        <h2 className="text-lg font-semibold">{t("review.notice_title")}</h2>
        <p className="text-sm">{meta?.notices.pre_run}</p>
        <p className="text-sm text-stone-600">{meta?.notices.similarity}</p>
        <label className="flex items-center gap-2 text-sm font-medium">
          <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} />
          {t("review.acknowledge")}
        </label>
        {runningJobs.length > 0 && <p className="text-sm text-stone-600">{t("review.wait_for_connection")}</p>}
        <button className="btn" disabled={!ack || !ms || chosen.length === 0 || busy || runningJobs.length > 0} onClick={start}>
          {busy ? t("review.starting") : t("review.start")}
        </button>
      </section>
    </div>
  );
}

export default function NewReviewPage() {
  return (
    <Suspense>
      <NewReview />
    </Suspense>
  );
}
