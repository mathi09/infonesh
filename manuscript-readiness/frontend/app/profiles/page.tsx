"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ConnectorStatus, ProfileSummary } from "@/lib/types";
import { JournalSearch } from "@/components/journal/JournalSearch";

export default function ProfilesPage() {
  const { t, locale } = useI18n();
  const [profiles, setProfiles] = useState<ProfileSummary[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<ConnectorStatus | null>(null);
  const router = useRouter();
  const load = useCallback(() => {
    api
      .get<ProfileSummary[]>("/api/profiles")
      .then(setProfiles)
      .catch((e) => setError(errorText(e, locale)));
  }, [locale]);
  useEffect(() => {
    load();
    api
      .get<ConnectorStatus>("/api/journals/status")
      .then(setStatus)
      .catch(() => setStatus(null));
  }, [load]);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">{t("profiles.title")}</h1>
        <Link href="/profiles/new" className="btn">
          {t("profiles.new")}
        </Link>
      </div>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      <section className="card space-y-3">
        <h2 className="text-lg font-semibold">{t("profiles.add_by_search")}</h2>
        {status && !status.connector_configured && (
          <p className="rounded bg-amber-50 p-3 text-sm text-amber-900">{t("review.connector_off")}</p>
        )}
        <JournalSearch
          disabled={!status?.connector_configured}
          onConnected={(c) => router.push(`/profiles/${c.profileId}`)}
          onUseExisting={(id) => router.push(`/profiles/${id}`)}
        />
      </section>
      {profiles?.length === 0 && <p className="card text-stone-600">{t("profiles.empty")}</p>}
      <ul className="space-y-2">
        {profiles?.map((p) => (
          <li key={p.id} className="card flex flex-wrap items-center gap-3">
            <div className="flex-1">
              <p className="font-semibold">{p.journal_name}</p>
              <p className="text-sm text-stone-500">
                {[p.publisher, p.issn_print, p.issn_online].filter(Boolean).join(" · ") || t("common.not_provided")}
              </p>
              <p className="text-xs text-stone-500">
                {t("report.last_verified")}: {p.last_verified_date ?? t("common.not_provided")} · {formatDate(p.updated_at, locale)}
              </p>
              {p.stale && <p className="text-xs text-amber-800">{t("profiles.stale")}</p>}
              {p.connector_status && (
                <p className="text-xs text-stone-500">
                  {t("profiles.connector")}: {t(`connector.status.${p.connector_status}`)}
                </p>
              )}
            </div>
            <span className="chip bg-stone-100 text-stone-600">
              {p.visibility === "shared" ? t("profiles.shared") : t("profiles.mine")}
            </span>
            <Link href={`/profiles/${p.id}`} className="btn-quiet">
              {p.mine ? t("profiles.edit") : t("profiles.open")}
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
