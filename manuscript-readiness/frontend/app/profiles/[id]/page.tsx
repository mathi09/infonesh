"use client";

import { use, useCallback, useEffect, useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { ProfileForm, type ProfileData } from "@/components/ProfileForm";
import { ConnectorJobView, useConnectorJob } from "@/components/journal/ConnectorJobView";
import { ManualFallback } from "@/components/journal/ManualFallback";
import { RequirementsTable } from "@/components/journal/RequirementsTable";
import { SourcesPanel } from "@/components/journal/SourcesPanel";
import type { ConnectorJob, ProfileChangeSet, RequirementsResponse, SourcesResponse } from "@/lib/types";

interface ProfileDetail {
  id: string;
  journal_name: string;
  publisher: string | null;
  issn_print: string | null;
  issn_online: string | null;
  visibility: "private" | "shared";
  mine: boolean;
  stale: boolean;
  last_verified_date: string | null;
  profile: ProfileData | null;
  versions: { id: string; version_no: number; created_at: string; change_note: string | null }[];
}

type Tab = "requirements" | "sources" | "manual" | "edit";
const NEEDS_MANUAL = new Set(["not_accessible", "manual", "template"]);

export default function ProfilePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const { t, locale } = useI18n();
  const [detail, setDetail] = useState<ProfileDetail | null>(null);
  const [reqs, setReqs] = useState<RequirementsResponse | null>(null);
  const [sources, setSources] = useState<SourcesResponse | null>(null);
  const [changes, setChanges] = useState<ProfileChangeSet[]>([]);
  const [tab, setTab] = useState<Tab | null>(null);
  const [startedJob, setStartedJob] = useState<ConnectorJob | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (): Promise<{ status: string; mine: boolean } | null> => {
    try {
      const [d, r, s, c] = await Promise.all([
        api.get<ProfileDetail>(`/api/profiles/${id}`),
        api.get<RequirementsResponse>(`/api/profiles/${id}/requirements`),
        api.get<SourcesResponse>(`/api/profiles/${id}/sources`),
        api.get<ProfileChangeSet[]>(`/api/profiles/${id}/changes`),
      ]);
      setDetail(d);
      setReqs(r);
      setSources(s);
      setChanges(c);
      setTab((cur) => cur ?? (NEEDS_MANUAL.has(s.connector_status) && d.mine ? "manual" : "requirements"));
      if (s.job && (s.job.status === "queued" || s.job.status === "running")) setStartedJob(s.job);
      return { status: s.connector_status, mine: d.mine };
    } catch (e) {
      setError(errorText(e, locale));
      return null;
    }
  }, [id, locale]);

  useEffect(() => {
    load();
  }, [load]);

  const { job } = useConnectorJob(startedJob, async () => {
    const now = await load();
    // When the journal could not be reached, take the owner straight to the paste or upload route.
    if (now && now.mine && NEEDS_MANUAL.has(now.status)) setTab("manual");
  });

  async function refresh() {
    setError(null);
    try {
      setStartedJob(await api.post<ConnectorJob>(`/api/profiles/${id}/refresh`, {}));
    } catch (e) {
      setError(errorText(e, locale));
    }
  }

  async function save(profile: ProfileData, visibility: string, note: string) {
    setBusy(true);
    setError(null);
    try {
      await api.put(`/api/profiles/${id}`, { profile, visibility, change_note: note || null });
      setMessage(t("profiles.saved"));
      await load();
    } catch (e) {
      setError(errorText(e, locale));
    } finally {
      setBusy(false);
    }
  }

  if (!detail || !reqs || !sources) return <p className="text-stone-500">{error ?? t("common.loading")}</p>;
  const running = job && (job.status === "queued" || job.status === "running");
  const tabs: Tab[] = ["requirements", "sources", "manual", ...(detail.mine && detail.profile ? (["edit"] as Tab[]) : [])];
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start gap-3">
        <div className="flex-1">
          <h1 className="text-2xl font-semibold">{detail.profile?.journal_name ?? detail.journal_name}</h1>
          <p className="text-sm text-stone-500">{[detail.publisher, detail.issn_print, detail.issn_online].filter(Boolean).join(" · ")}</p>
          <p className="text-xs text-stone-500">
            {t("report.last_verified")}: {detail.last_verified_date ?? t("common.not_provided")} · {t("profiles.connector")}:{" "}
            {t(`connector.status.${sources.connector_status}`)}
          </p>
        </div>
        <button className="btn-quiet" disabled={Boolean(running)} onClick={refresh}>
          {running ? t("profiles.refreshing") : t("profiles.refresh")}
        </button>
      </div>
      {detail.stale && <p className="rounded bg-amber-50 p-3 text-sm text-amber-900">{t("profiles.stale_warning")}</p>}
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {message && <p className="rounded bg-emerald-50 p-3 text-sm text-emerald-800">{message}</p>}
      {job && (
        <section className="card">
          <h2 className="mb-2 text-lg font-semibold">{t("profiles.latest_job")}</h2>
          <ConnectorJobView job={job} />
        </section>
      )}
      {NEEDS_MANUAL.has(sources.connector_status) && (
        <p className="rounded bg-amber-50 p-3 text-sm text-amber-900">{t(`profiles.needs_manual.${sources.connector_status}`)}</p>
      )}

      <div className="flex flex-wrap gap-2 border-b border-stone-200" role="tablist">
        {tabs.map((x) => (
          <button
            key={x}
            role="tab"
            aria-selected={tab === x}
            onClick={() => setTab(x)}
            className={`-mb-px rounded-t-md border px-3 py-2 text-sm ${
              tab === x ? "border-stone-200 border-b-white bg-white font-semibold" : "border-transparent text-stone-600"
            }`}
          >
            {t(`profiles.tab.${x}`)}
          </button>
        ))}
      </div>

      {tab === "requirements" && (
        <section className="card">
          {sources.connector_status === "pending" ? (
            <p className="text-sm text-stone-600">{t("profiles.pending_note")}</p>
          ) : (
            <RequirementsTable data={reqs} canEdit={detail.mine} onConfirmed={load} />
          )}
        </section>
      )}
      {tab === "sources" && (
        <section className="card">
          <SourcesPanel sources={sources} changes={changes} />
        </section>
      )}
      {tab === "manual" && (
        <section className="card">
          <ManualFallback
            profileId={id}
            canEdit={detail.mine}
            onJob={(j) => setStartedJob(j)}
            onTemplate={() => {
              setMessage(t("manual.template_applied"));
              load();
            }}
          />
        </section>
      )}
      {tab === "edit" && detail.profile && (
        <>
          <details className="card text-sm">
            <summary className="cursor-pointer font-medium">
              {t("profiles.versions")} ({detail.versions.length})
            </summary>
            <ul className="mt-2 space-y-1">
              {detail.versions.map((v) => (
                <li key={v.id}>
                  v{v.version_no} · {formatDate(v.created_at, locale)} {v.change_note && `· ${v.change_note}`}
                </li>
              ))}
            </ul>
          </details>
          <p className="text-sm text-stone-600">{t("profiles.edit_note")}</p>
          <ProfileForm key={detail.versions.length} initial={detail.profile} visibility={detail.visibility} onSubmit={save} busy={busy} />
        </>
      )}
    </div>
  );
}
