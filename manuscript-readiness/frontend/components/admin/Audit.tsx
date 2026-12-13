"use client";

import { useState } from "react";
import { dateLocale } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AuditEntry } from "@/lib/types";
import { Loading, useAdminData } from "./shared";

const FILTERS = ["", "admin.", "auth.", "cli."];
const PAGE = 100;

export function Audit() {
  const { t, locale } = useI18n();
  const [filter, setFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const { data, error } = useAdminData<{ total: number; entries: AuditEntry[] }>(
    `/api/admin/audit?limit=${PAGE}&offset=${offset}${filter ? `&action=${encodeURIComponent(filter)}` : ""}`,
  );
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm">
          {t("admin.audit_filter")}
          <select
            className="input"
            value={filter}
            onChange={(e) => {
              setFilter(e.target.value);
              setOffset(0);
            }}
          >
            {FILTERS.map((f) => (
              <option key={f} value={f}>
                {t(`admin.audit_kind.${f.replace(".", "") || "all"}`)}
              </option>
            ))}
          </select>
        </label>
        {data && <span className="text-sm text-stone-500">{t("admin.audit_total", { n: data.total })}</span>}
      </div>
      {!data ? (
        <Loading error={error} />
      ) : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-stone-50 text-start text-xs uppercase text-stone-500">
              <tr>
                <th className="px-3 py-2">{t("admin.col.when")}</th>
                <th className="px-3 py-2">{t("admin.col.who")}</th>
                <th className="px-3 py-2">{t("admin.col.action")}</th>
                <th className="px-3 py-2">{t("admin.col.details")}</th>
              </tr>
            </thead>
            <tbody>
              {data.entries.map((e) => (
                <tr key={e.id} className="border-t border-stone-100 align-top">
                  <td className="whitespace-nowrap px-3 py-2 tabular-nums">
                    {e.created_at ? new Date(e.created_at).toLocaleString(dateLocale(locale)) : ""}
                  </td>
                  <td className="px-3 py-2">
                    {e.actor_email ?? ""}
                    {e.ip && <div className="text-xs text-stone-500">{e.ip}</div>}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs">{e.action}</td>
                  <td className="px-3 py-2 font-mono text-xs text-stone-600">
                    {e.details ? JSON.stringify(e.details) : ""}
                    {e.target_type && !e.details && `${e.target_type} ${e.target_id ?? ""}`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {data && data.total > PAGE && (
        <div className="flex gap-2">
          <button type="button" className="btn-quiet" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE))}>
            {t("admin.newer")}
          </button>
          <button type="button" className="btn-quiet" disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>
            {t("admin.older")}
          </button>
        </div>
      )}
    </div>
  );
}
