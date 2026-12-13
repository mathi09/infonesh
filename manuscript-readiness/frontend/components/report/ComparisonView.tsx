"use client";

import { formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Comparison } from "@/lib/types";

const EFFORT_TONE: Record<string, string> = {
  Low: "bg-emerald-100 text-emerald-800",
  Medium: "bg-amber-100 text-amber-800",
  High: "bg-red-100 text-red-800",
};

const INDEX_TONE: Record<string, string> = {
  listed: "text-emerald-800",
  not_listed: "text-stone-700",
  not_checked: "text-stone-400",
  error: "text-red-700",
};

/** One row per journal, sorted by fewest changes needed. Ranks preparation effort, not acceptance (Section 8). */
export function ComparisonView({ data, onOpen }: { data: Comparison; onOpen: (targetId: string) => void }) {
  const { t, locale } = useI18n();
  return (
    <section className="card space-y-4">
      <div>
        <h2 className="text-lg font-semibold">{t("comparison.title")}</h2>
        <p className="mt-1 rounded bg-sky-50 p-3 text-sm text-sky-900" role="note">
          {data.notice}
        </p>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[880px] text-start text-sm">
          <thead className="border-b border-stone-200 text-xs uppercase text-stone-500">
            <tr>
              <th className="py-2 pe-3">#</th>
              <th className="py-2 pe-3">{t("comparison.journal")}</th>
              <th className="py-2 pe-3">{t("comparison.indexing")}</th>
              <th className="py-2 pe-3">{t("comparison.scope_fit")}</th>
              <th className="py-2 pe-3">{t("comparison.compliance")}</th>
              <th className="py-2 pe-3">{t("comparison.changes")}</th>
              <th className="py-2">{t("comparison.effort")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100 align-top">
            {data.journals.map((j) => (
              <tr key={j.target_id}>
                <td className="py-3 pe-3 font-semibold">{j.rank}</td>
                <td className="py-3 pe-3">
                  <button className="text-start font-semibold text-accent underline" onClick={() => onOpen(j.target_id)}>
                    {j.journal_name}
                  </button>
                  <p className="text-xs text-stone-500">{j.publisher ?? t("common.not_provided")}</p>
                  <p className="text-xs text-stone-500">
                    {t("comparison.score")}: {j.overall_score ?? "–"} · v{j.profile_version}
                  </p>
                  {j.warnings.map((w) => (
                    <p key={w.key} className="mt-1 rounded bg-red-50 p-1 text-xs text-red-800">
                      {w.message}
                    </p>
                  ))}
                </td>
                <td className="py-3 pe-3 text-xs">
                  <ul className="space-y-0.5">
                    {j.indexing.map((i) => (
                      <li key={i.index} title={[i.source, i.retrieved_at && formatDate(i.retrieved_at, locale)].filter(Boolean).join(", ")}>
                        {i.label}: <span className={INDEX_TONE[i.status] ?? ""}>{i.status_label}</span>
                      </li>
                    ))}
                  </ul>
                  {j.metrics.map((m) => (
                    <p key={`${m.name}-${m.year}`} className="text-stone-600">
                      {m.name} {String(m.value)} {m.year ? `(${m.year})` : ""}
                    </p>
                  ))}
                </td>
                <td className="py-3 pe-3 text-xs">
                  {j.scope_fit.status === "done" ? (
                    <span
                      className={`chip whitespace-nowrap ${j.scope_fit.fit === "Strong" ? "bg-emerald-100 text-emerald-900" : j.scope_fit.fit === "Moderate" ? "bg-amber-100 text-amber-900" : "bg-red-100 text-red-900"}`}
                    >
                      {j.scope_fit.label}
                    </span>
                  ) : (
                    <span className="text-stone-500" title={j.scope_fit.reason_label ?? undefined}>
                      {j.scope_fit.label}
                    </span>
                  )}
                </td>
                <td className="py-3 pe-3 text-xs">
                  <span className="text-emerald-800">
                    {t("comparison.pass")} {j.compliance_counts.pass ?? 0}
                  </span>
                  {" · "}
                  <span className="text-amber-800">
                    {t("comparison.check")} {j.compliance_counts.check ?? 0}
                  </span>
                  {" · "}
                  <span className="text-red-800">
                    {t("comparison.fail")} {j.compliance_counts.fail ?? 0}
                  </span>
                  {(j.compliance_counts.not_provided ?? 0) > 0 && (
                    <p className="text-stone-500">{t("comparison.not_provided_n", { n: j.compliance_counts.not_provided })}</p>
                  )}
                </td>
                <td className="py-3 pe-3">
                  {j.changes.length === 0 ? (
                    <span className="text-xs text-stone-500">{t("comparison.no_changes")}</span>
                  ) : (
                    <ul className="list-disc space-y-0.5 ps-4 text-xs">
                      {j.changes.map((c, i) => (
                        <li key={i}>
                          {c.label}
                          {c.certainty === "check" && (
                            <span className="ms-1 chip bg-amber-100 text-amber-800">{t("comparison.check_label")}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </td>
                <td className="py-3">
                  <span className={`chip ${EFFORT_TONE[j.effort] ?? "bg-stone-100"}`}>{j.effort_label}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-stone-500">{data.effort_explanation}</p>
    </section>
  );
}
