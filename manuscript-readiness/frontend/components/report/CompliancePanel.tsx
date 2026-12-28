"use client";

import { useI18n } from "@/lib/i18n";
import type { ComplianceRow } from "@/lib/types";
import { ResultChip } from "@/components/Chips";

function show(value: unknown, np: string, t: (k: string) => string): string {
  const name = (k: string) => (t(`values.${k}`) === `values.${k}` ? k.replaceAll("_", " ") : t(`values.${k}`));
  if (value === null || value === undefined || value === "") return np;
  if (Array.isArray(value)) return value.length ? value.join(", ") : np;
  if (typeof value === "object") {
    const parts = Object.entries(value as Record<string, unknown>)
      .filter(([, v]) => v !== null && v !== false && !(Array.isArray(v) && v.length === 0))
      .map(([k, v]) => (v === true ? name(k) : `${name(k)}: ${Array.isArray(v) ? v.join(", ") : v}`));
    return parts.length ? parts.join("; ") : np;
  }
  return typeof value === "boolean" ? (value ? t("common.yes") : t("common.no")) : String(value);
}

export function CompliancePanel({ rows }: { rows: ComplianceRow[] }) {
  const { t } = useI18n();
  const np = t("common.not_provided");
  return (
    <section className="card overflow-x-auto">
      <h2 className="mb-3 text-lg font-semibold">{t("report.compliance")}</h2>
      <table className="w-full text-start text-sm">
        <thead className="text-stone-500">
          <tr>
            <th className="py-1 pe-3 font-medium">{t("report.requirement")}</th>
            <th className="py-1 pe-3 font-medium">{t("report.journal_value")}</th>
            <th className="py-1 font-medium">{t("report.result")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-stone-100">
          {rows.map((r) => (
            <tr key={r.requirement}>
              <td className="py-1.5 pe-3">{r.label}</td>
              <td className="max-w-md py-1.5 pe-3 text-stone-600">{r.profile_value_label ?? show(r.profile_value, np, t)}</td>
              <td className="py-1.5">
                <ResultChip result={r.result} label={r.result_label} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
