"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AppNotification, Manuscript, RunSummary } from "@/lib/types";
import { StatusChip } from "@/components/Chips";

export default function Dashboard() {
  const { t, locale } = useI18n();
  const [manuscripts, setManuscripts] = useState<Manuscript[] | null>(null);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [notes, setNotes] = useState<AppNotification[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([api.get<Manuscript[]>("/api/manuscripts"), api.get<RunSummary[]>("/api/runs")])
      .then(([m, r]) => {
        setManuscripts(m);
        setRuns(r);
      })
      .catch((e) => setError(errorText(e, locale)));
    api
      .get<AppNotification[]>("/api/notifications")
      .then(setNotes)
      .catch(() => setNotes([]));
  }, [locale]);

  useEffect(load, [load]);

  async function dismiss(id: string) {
    await api.post(`/api/notifications/${id}/read`, {}).catch(() => undefined);
    setNotes((n) => n.filter((x) => x.id !== id));
  }

  async function deleteNow(id: string) {
    if (!window.confirm(t("dashboard.delete_confirm"))) return;
    try {
      await api.del(`/api/manuscripts/${id}`);
      load();
    } catch (e) {
      setError(errorText(e, locale));
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{t("dashboard.title")}</h1>
        <Link href="/review/new" className="btn">
          {t("dashboard.start")}
        </Link>
      </div>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {notes.length > 0 && (
        <section className="card border-amber-300 bg-amber-50/40">
          <h2 className="mb-2 text-lg font-semibold">{t("notifications.title")}</h2>
          <ul className="space-y-2 text-sm">
            {notes.map((n) => (
              <li key={n.id} className="flex flex-wrap items-start gap-2">
                <div className="min-w-0 flex-1">
                  <p>{t("notifications.profile_changed", { journal: n.params.journal_name ?? "" })}</p>
                  {n.params.fields && n.params.fields.length > 0 && (
                    <p className="text-xs text-stone-600">
                      {t("notifications.fields", { fields: n.params.fields.map((f) => t(`fields.${f}`)).join(", ") })}
                    </p>
                  )}
                  <p className="text-xs text-stone-500">{formatDate(n.created_at, locale)}</p>
                </div>
                {n.params.profile_id && (
                  <Link href={`/profiles/${n.params.profile_id}`} className="btn-quiet">
                    {t("notifications.open_profile")}
                  </Link>
                )}
                <button className="btn-quiet" onClick={() => dismiss(n.id)}>
                  {t("notifications.dismiss")}
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}
      {manuscripts === null && !error && <p className="text-stone-500">{t("common.loading")}</p>}
      {manuscripts?.length === 0 && <p className="card text-stone-600">{t("dashboard.empty")}</p>}
      {manuscripts?.map((m) => {
        const mine = runs.filter((r) => r.manuscript_id === m.id);
        return (
          <section key={m.id} className="card">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-lg font-semibold">{m.structure?.title || m.filename}</h2>
                <p className="text-sm text-stone-500">
                  {m.filename} · {t("dashboard.version", { n: m.version_no })} · {m.word_count.toLocaleString()} {t("common.words")} ·{" "}
                  {t("dashboard.uploaded", { date: formatDate(m.uploaded_at, locale) })}
                </p>
                <p className="text-sm text-stone-500">
                  {m.deleted ? t("dashboard.deleted") : t("dashboard.expires", { date: formatDate(m.expires_at, locale) })}
                </p>
              </div>
              {!m.deleted && (
                <div className="flex gap-2">
                  <Link href={`/review/new?version_of=${m.id}`} className="btn-quiet">
                    {t("dashboard.new_version")}
                  </Link>
                  <button className="btn-quiet text-red-700" onClick={() => deleteNow(m.id)}>
                    {t("dashboard.delete_now")}
                  </button>
                </div>
              )}
            </div>
            <h3 className="mt-4 text-sm font-semibold text-stone-600">{t("dashboard.runs")}</h3>
            {mine.length === 0 ? (
              <p className="text-sm text-stone-500">{t("dashboard.no_runs")}</p>
            ) : (
              <ul className="mt-1 divide-y divide-stone-100 text-sm">
                {mine.map((r) => (
                  <li key={r.id} className="flex flex-wrap items-center gap-3 py-2">
                    <span className="text-stone-500">{formatDate(r.created_at, locale)}</span>
                    <StatusChip status={r.status} />
                    <span className="flex-1">
                      {r.journals.map((j) => (
                        <span key={j.target_id} className="mr-3">
                          {j.journal_name}
                          {j.overall_score !== null && <strong className="ml-1 text-accent">{j.overall_score}</strong>}
                        </span>
                      ))}
                    </span>
                    <Link href={`/runs/${r.id}`} className="btn-quiet">
                      {t("dashboard.open_report")}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
        );
      })}
    </div>
  );
}
