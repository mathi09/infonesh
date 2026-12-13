"use client";

import { useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";
import type { RequirementRow, RequirementsResponse } from "@/lib/types";
import { SourceRef } from "@/components/SourceRef";

const STATE_TONE: Record<string, string> = {
  auto: "bg-emerald-100 text-emerald-800",
  confirmed: "bg-emerald-100 text-emerald-800",
  manual: "bg-sky-100 text-sky-800",
  database: "bg-sky-100 text-sky-800",
  check: "bg-amber-100 text-amber-800",
  template: "bg-amber-100 text-amber-800",
  not_stated: "bg-stone-100 text-stone-600",
  not_extracted: "bg-stone-100 text-stone-600",
  not_provided: "bg-stone-100 text-stone-600",
};

function Value({ row }: { row: RequirementRow }) {
  const { t } = useI18n();
  const meta = useMeta();
  const v = row.value;
  if (v === null || v === undefined || v === "" || (Array.isArray(v) && v.length === 0)) {
    return <span className="text-stone-400">{"–"}</span>;
  }
  if (typeof v === "boolean") return <>{v ? t("common.yes") : t("common.no")}</>;
  if (row.kind === "declarations" && Array.isArray(v)) {
    const label = (k: string) => meta?.declaration_kinds.find((o) => o.value === k)?.label ?? k;
    return <>{v.map((k) => label(String(k))).join(", ")}</>;
  }
  if (Array.isArray(v)) return <>{v.map(String).join("; ")}</>;
  if (row.kind === "verbatim" && typeof v === "string" && v.length > 160) {
    return (
      <details>
        <summary className="cursor-pointer">
          {v.slice(0, 160)}
          {"…"}
        </summary>
        <p className="mt-1 whitespace-pre-wrap">{v}</p>
      </details>
    );
  }
  return <>{typeof v === "number" ? v.toLocaleString() : String(v)}</>;
}

/** Every requirement the connector looks for: value, where it came from, and how the checks use it (6.4). */
export function RequirementsTable({
  data,
  canEdit,
  onConfirmed,
}: {
  data: RequirementsResponse;
  canEdit: boolean;
  onConfirmed: () => void;
}) {
  const { t, locale } = useI18n();
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const source = (r: RequirementRow) => {
    const date = formatDate(r.retrieved_at, locale) || t("common.not_provided");
    const link = <SourceRef url={r.url} />;
    switch (r.state) {
      case "auto":
      case "check":
        return (
          <>
            {t("req.auto_from")} {link} {t("req.on_date", { date })}
          </>
        );
      case "confirmed":
        return (
          <>
            {t("req.confirmed")}{" "}
            {r.url && (
              <>
                {t("req.source")}: {link}, {date}
              </>
            )}
          </>
        );
      case "database":
        return (
          <>
            {t("req.database")} {link} {r.retrieved_at && t("req.on_date", { date })}
          </>
        );
      default:
        return <>{t(`req.state_text.${r.state}`)}</>;
    }
  };

  async function confirm() {
    setBusy(true);
    setError(null);
    try {
      await api.post(`/api/profiles/${data.profile_id}/confirm`, { fields: selected });
      setSelected([]);
      onConfirmed();
    } catch (e) {
      setError(errorText(e, locale));
    } finally {
      setBusy(false);
    }
  }

  const confirmable = (r: RequirementRow) => canEdit && (r.state === "auto" || r.state === "check");
  return (
    <div className="space-y-3 text-sm">
      <p className="text-stone-600">{t("req.intro")}</p>
      {data.extraction && (
        <p className="text-xs text-stone-500">
          {t("req.extraction_note", {
            prompt: data.extraction.prompt_version,
            model: data.extraction.model ?? t("common.not_provided"),
            date: formatDate(data.extraction.at, locale),
          })}
        </p>
      )}
      {error && <p className="rounded bg-red-50 p-2 text-red-800">{error}</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-start">
          <thead className="border-b border-stone-200 text-xs uppercase text-stone-500">
            <tr>
              {canEdit && <th className="w-8 py-2" />}
              <th className="py-2 pe-3">{t("req.requirement")}</th>
              <th className="py-2 pe-3">{t("req.value")}</th>
              <th className="py-2 pe-3">{t("req.status")}</th>
              <th className="py-2">{t("req.where_from")}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-stone-100 align-top">
            {data.rows.map((r) => (
              <tr key={r.field}>
                {canEdit && (
                  <td className="py-2">
                    {confirmable(r) && (
                      <input
                        type="checkbox"
                        aria-label={t("req.select_confirm")}
                        checked={selected.includes(r.field)}
                        onChange={() => setSelected((s) => (s.includes(r.field) ? s.filter((x) => x !== r.field) : [...s, r.field]))}
                      />
                    )}
                  </td>
                )}
                <td className="py-2 pe-3 font-medium">{t(`fields.${r.field}`)}</td>
                <td className="max-w-xs py-2 pe-3">
                  <Value row={r} />
                </td>
                <td className="py-2 pe-3">
                  <span className={`chip ${STATE_TONE[r.state] ?? "bg-stone-100"}`}>{t(`req.state.${r.state}`)}</span>
                  {r.confidence && (r.state === "auto" || r.state === "check") && (
                    <p className="mt-1 text-xs text-stone-500">{t("req.confidence", { level: t(`req.level.${r.confidence}`) })}</p>
                  )}
                </td>
                <td className="py-2 text-xs text-stone-600">
                  <p>{source(r)}</p>
                  {r.source_sentence && (
                    <blockquote className="mt-1 border-s-2 border-stone-300 ps-2 italic">{r.source_sentence}</blockquote>
                  )}
                  {r.notes.map((n) => (
                    <p key={n} className="mt-1 text-amber-800">
                      {n}
                    </p>
                  ))}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {canEdit && (
        <div className="flex flex-wrap items-center gap-3">
          <button className="btn" disabled={busy || selected.length === 0} onClick={confirm}>
            {t("req.confirm_selected", { n: selected.length })}
          </button>
          <span className="text-xs text-stone-500">{t("req.correct_hint")}</span>
        </div>
      )}
    </div>
  );
}
