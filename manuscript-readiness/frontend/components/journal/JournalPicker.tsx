"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";
import { ConnectorJobView, useConnectorJob } from "@/components/journal/ConnectorJobView";
import { JournalSearch, type Connected } from "@/components/journal/JournalSearch";
import type { ConnectorJob, ConnectorStatus, ProfileSummary } from "@/lib/types";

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

/**
 * Choose target journals: search and connect new ones, or tick existing profiles. Shared by New review and
 * Batch review. The page keeps the chosen ids and their names; the picker reports when a connection is still running.
 */
export function JournalPicker({
  chosen,
  setChosen,
  names,
  setNames,
  onBusyChange,
  onError,
}: {
  chosen: string[];
  setChosen: (update: (c: string[]) => string[]) => void;
  names: Record<string, string>;
  setNames: (update: (n: Record<string, string>) => Record<string, string>) => void;
  onBusyChange: (busy: boolean) => void;
  onError: (message: string) => void;
}) {
  const { t, locale } = useI18n();
  const meta = useMeta();
  const [profiles, setProfiles] = useState<ProfileSummary[]>([]);
  const [jobs, setJobs] = useState<Record<string, ConnectorJob | null>>({});
  const [runningJobs, setRunningJobs] = useState<string[]>([]);
  const [status, setStatus] = useState<ConnectorStatus | null>(null);

  const loadProfiles = useCallback(() => {
    api
      .get<ProfileSummary[]>("/api/profiles")
      .then(setProfiles)
      .catch((e) => onError(errorText(e, locale)));
  }, [locale, onError]);

  useEffect(() => {
    loadProfiles();
    api
      .get<ConnectorStatus>("/api/journals/status")
      .then(setStatus)
      .catch(() => setStatus(null));
  }, [loadProfiles]);

  useEffect(() => onBusyChange(runningJobs.length > 0), [runningJobs, onBusyChange]);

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

  function remove(id: string) {
    setChosen((c) => c.filter((x) => x !== id));
    onRunning(id, false);
  }

  const nameOf = (id: string) => names[id] ?? profiles.find((p) => p.id === id)?.journal_name ?? id;
  const max = meta?.max_journals_per_run ?? 5;

  return (
    <div className="space-y-4">
      <p className="text-sm text-stone-600">{t("review.journals_hint", { max })}</p>
      {status && !status.connector_configured && (
        <p className="rounded bg-amber-50 p-3 text-sm text-amber-900">{t("review.connector_off")}</p>
      )}
      {status?.connector_configured && !status.ai.available && (
        <p className="rounded bg-stone-100 p-3 text-sm text-stone-700">{t("review.ai_off")}</p>
      )}
      <JournalSearch disabled={!status?.connector_configured} onConnected={onConnected} onUseExisting={(id, name) => select(id, name)} />

      {chosen.length > 0 && (
        <div>
          <h3 className="mb-1 text-sm font-semibold">{t("review.selected", { n: chosen.length, max })}</h3>
          <ul className="space-y-2">
            {chosen.map((id) => (
              <SelectedJournal
                key={id}
                profile={{ id, name: nameOf(id) }}
                job={jobs[id] ?? null}
                onRemove={() => remove(id)}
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
                    onChange={() => (chosen.includes(p.id) ? remove(p.id) : select(p.id, p.journal_name))}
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
    </div>
  );
}
