"use client";

import { formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { UsageReport } from "@/lib/types";
import { Loading, useAdminData, usd } from "./shared";

export function Usage() {
  const { t, locale } = useI18n();
  const { data, error } = useAdminData<UsageReport>("/api/admin/usage?months=6");
  if (!data) return <Loading error={error} />;
  return (
    <div className="space-y-4">
      <p className="text-sm text-stone-600">{t("admin.usage_intro", { date: formatDate(data.since, locale) })}</p>
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-sm">
          <caption className="sr-only">{t("admin.tab.usage")}</caption>
          <thead className="bg-stone-50 text-left text-xs uppercase text-stone-500">
            <tr>
              <th className="px-3 py-2">{t("admin.col.month")}</th>
              <th className="px-3 py-2">{t("admin.col.user")}</th>
              <th className="px-3 py-2 text-right">{t("admin.col.runs")}</th>
              <th className="px-3 py-2 text-right">{t("admin.col.words")}</th>
              <th className="px-3 py-2 text-right">{t("admin.col.ai_calls")}</th>
              <th className="px-3 py-2 text-right">{t("admin.col.tokens")}</th>
              <th className="px-3 py-2 text-right">{t("admin.col.cost")}</th>
            </tr>
          </thead>
          <tbody>
            {data.rows.length === 0 && (
              <tr>
                <td colSpan={7} className="px-3 py-4 text-center text-stone-500">
                  {t("admin.no_usage")}
                </td>
              </tr>
            )}
            {data.rows.map((r) => (
              <tr key={`${r.user_id}-${r.month}`} className="border-t border-stone-100">
                <td className="px-3 py-2 tabular-nums">{r.month}</td>
                <td className="px-3 py-2">{r.email ?? r.user_id}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.runs}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.words.toLocaleString()}</td>
                <td className="px-3 py-2 text-right tabular-nums">
                  {r.ai_calls}
                  {r.ai_failed_calls > 0 && (
                    <span className="text-xs text-stone-500"> ({t("admin.failed", { n: r.ai_failed_calls })})</span>
                  )}
                </td>
                <td className="px-3 py-2 text-right tabular-nums">{(r.tokens_in + r.tokens_out).toLocaleString()}</td>
                <td className="px-3 py-2 text-right tabular-nums">{r.cost_known ? usd(r.ai_cost_usd) : t("common.not_provided")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <section className="card space-y-2">
        <h2 className="text-lg font-semibold">{t("admin.by_module")}</h2>
        {data.modules_this_month.length === 0 ? (
          <p className="text-sm text-stone-500">{t("admin.no_usage")}</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase text-stone-500">
              <tr>
                <th className="py-1">{t("admin.col.module")}</th>
                <th className="py-1 text-right">{t("admin.col.ai_calls")}</th>
                <th className="py-1 text-right">{t("admin.col.tokens")}</th>
                <th className="py-1 text-right">{t("admin.col.cost")}</th>
              </tr>
            </thead>
            <tbody>
              {data.modules_this_month.map((m) => (
                <tr key={m.module} className="border-t border-stone-100">
                  <td className="py-1">{m.module}</td>
                  <td className="py-1 text-right tabular-nums">{m.calls}</td>
                  <td className="py-1 text-right tabular-nums">{(m.tokens_in + m.tokens_out).toLocaleString()}</td>
                  <td className="py-1 text-right tabular-nums">{usd(m.ai_cost_usd)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <p className="text-xs text-stone-500">{t("admin.metadata_only")}</p>
    </div>
  );
}
