"use client";

import Link from "next/link";
import { useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { LibraryView } from "@/lib/types";
import { Loading, useAdminData } from "./shared";

export function Library() {
  const { t, locale } = useI18n();
  const { data, error, reload } = useAdminData<LibraryView>("/api/admin/profiles");
  const [msg, setMsg] = useState<string | null>(null);

  async function unshare(id: string) {
    setMsg(null);
    try {
      await api.post(`/api/admin/profiles/${id}/unshare`, {});
      reload();
    } catch (e) {
      setMsg(errorText(e, locale));
    }
  }

  async function refreshAll() {
    setMsg(null);
    try {
      await api.post("/api/admin/profiles/refresh-all", {});
      setMsg(t("admin.refresh_started"));
    } catch (e) {
      setMsg(errorText(e, locale));
    }
  }

  if (!data) return <Loading error={error} />;
  const unreachable = (data.last_refresh?.results?.journals ?? []).filter((j) => !j.reached);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <p className="text-sm text-stone-600">{t("admin.library_intro")}</p>
        <button type="button" className="btn ms-auto" onClick={refreshAll}>
          {t("admin.refresh_all")}
        </button>
      </div>
      {msg && (
        <p role="status" className="text-sm text-stone-700">
          {msg}
        </p>
      )}
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-sm">
          <thead className="bg-stone-50 text-start text-xs uppercase text-stone-500">
            <tr>
              <th className="px-3 py-2">{t("admin.col.journal")}</th>
              <th className="px-3 py-2">ISSN</th>
              <th className="px-3 py-2">{t("admin.col.verified")}</th>
              <th className="px-3 py-2">{t("admin.col.actions")}</th>
            </tr>
          </thead>
          <tbody>
            {data.profiles.length === 0 && (
              <tr>
                <td colSpan={4} className="px-3 py-4 text-center text-stone-500">
                  {t("admin.library_empty")}
                </td>
              </tr>
            )}
            {data.profiles.map((p) => (
              <tr key={p.id} className="border-t border-stone-100">
                <td className="px-3 py-2">
                  <Link href={`/profiles/${p.id}`} className="font-medium text-accent underline">
                    {p.journal_name}
                  </Link>
                  {p.publisher && <div className="text-xs text-stone-500">{p.publisher}</div>}
                </td>
                <td className="px-3 py-2 tabular-nums">{[p.issn_print, p.issn_online].filter(Boolean).join(" / ")}</td>
                <td className="px-3 py-2">
                  {p.last_verified_date ? formatDate(p.last_verified_date, locale) : t("common.not_provided")}
                  {p.older_than_12_months && <span className="chip ms-2 bg-amber-100 text-amber-900">{t("admin.older_12")}</span>}
                  {!p.older_than_12_months && p.refresh_due && (
                    <span className="chip ms-2 bg-stone-100 text-stone-700">{t("admin.refresh_due")}</span>
                  )}
                </td>
                <td className="px-3 py-2">
                  <button type="button" className="btn-quiet text-xs" onClick={() => unshare(p.id)}>
                    {t("admin.unshare")}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <section className="card space-y-2 text-sm">
        <h2 className="text-lg font-semibold">{t("admin.last_refresh")}</h2>
        {!data.last_refresh ? (
          <p className="text-stone-500">{t("admin.no_refresh_yet")}</p>
        ) : (
          <>
            <p>{t("admin.refresh_when", { date: formatDate(data.last_refresh.finished_at ?? data.last_refresh.started_at, locale) })}</p>
            {unreachable.length === 0 ? (
              <p>{t("admin.refresh_all_reached")}</p>
            ) : (
              <>
                <p>{t("admin.refresh_unreachable")}</p>
                <ul className="list-disc ps-5">
                  {unreachable.map((j) => (
                    <li key={j.journal_name}>{j.journal_name}</li>
                  ))}
                </ul>
              </>
            )}
          </>
        )}
      </section>
    </div>
  );
}
