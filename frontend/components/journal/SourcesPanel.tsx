"use client";

import { formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ProfileChangeSet, SourcesResponse } from "@/lib/types";
import { StatusChip } from "@/components/Chips";
import { SourceRef, useFoundByLabel } from "@/components/SourceRef";

function show(v: unknown, none: string): string {
  if (v === null || v === undefined || v === "" || (Array.isArray(v) && v.length === 0)) return none;
  if (Array.isArray(v)) return v.map(String).join("; ");
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

/** Pages fetched for the journal (with refusals), and requirement changes over time (6.3, 6.5). */
export function SourcesPanel({ sources, changes }: { sources: SourcesResponse; changes: ProfileChangeSet[] }) {
  const { t, locale } = useI18n();
  const foundBy = useFoundByLabel();
  const none = t("common.not_provided");
  return (
    <div className="space-y-5 text-sm">
      <div>
        <p className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{t("sources.status")}:</span>
          <span>{t(`connector.status.${sources.connector_status}`)}</span>
          <span className="text-stone-500">
            · {t("sources.last_fetched")}: {sources.last_fetched_at ? formatDate(sources.last_fetched_at, locale) : t("sources.never")}
          </span>
          {sources.refresh_due && <span className="chip bg-amber-100 text-amber-800">{t("sources.refresh_due")}</span>}
        </p>
      </div>
      <div>
        <h3 className="mb-1 font-semibold">{t("sources.pages")}</h3>
        {sources.pages.length === 0 ? (
          <p className="text-stone-600">{t("sources.no_pages")}</p>
        ) : (
          <ul className="divide-y divide-stone-100">
            {sources.pages.map((p, i) => (
              <li key={i} className="py-2">
                <div className="flex flex-wrap items-center gap-2">
                  <StatusChip
                    status={p.access_status === "ok" ? "done" : p.access_status === "not_found" ? "queued" : "failed"}
                    label={t(`access.${p.access_status}`)}
                  />
                  <span className="chip bg-stone-100 text-stone-600">{t(`page_type.${p.page_type}`)}</span>
                  <SourceRef url={p.url} label={p.title} />
                </div>
                <p className="mt-0.5 text-xs text-stone-500">
                  {t("sources.retrieved", { date: formatDate(p.retrieved_at, locale) || none })}
                  {p.words > 0 && ` · ${p.words.toLocaleString()} ${t("common.words")}`}
                  {p.found_by && ` · ${t("sources.found_by", { how: foundBy(p.found_by) })}`}
                  {p.content_hash && ` · ${t("sources.hash")} ${p.content_hash.slice(0, 12)}`}
                  {p.http_status && ` · HTTP ${p.http_status}`}
                </p>
                {p.access_status !== "ok" && p.access_status !== "not_found" && (
                  <p className="mt-0.5 text-xs text-red-700">{t("sources.stopped")}</p>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
      <div>
        <h3 className="mb-1 font-semibold">{t("sources.changes")}</h3>
        {changes.length === 0 ? (
          <p className="text-stone-600">{t("sources.no_changes")}</p>
        ) : (
          <ul className="space-y-3">
            {changes.map((c) => (
              <li key={c.id}>
                <p className="text-xs font-medium text-stone-500">{formatDate(c.detected_at, locale)}</p>
                <table className="mt-1 w-full text-start text-xs">
                  <thead className="text-stone-500">
                    <tr>
                      <th className="py-1 pe-2">{t("req.requirement")}</th>
                      <th className="py-1 pe-2">{t("sources.old")}</th>
                      <th className="py-1 pe-2">{t("sources.new")}</th>
                      <th className="py-1">{t("sources.sentence")}</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-stone-100 align-top">
                    {c.changes.map((ch, i) => (
                      <tr key={i}>
                        <td className="py-1 pe-2 font-medium">{t(`fields.${ch.field}`)}</td>
                        <td className="py-1 pe-2 text-red-800 line-through decoration-red-300">{show(ch.old, none)}</td>
                        <td className="py-1 pe-2 text-emerald-800">{show(ch.new, t("req.state_text.not_stated"))}</td>
                        <td className="py-1 italic text-stone-600">
                          {ch.source_sentence ?? "–"}
                          {ch.url?.startsWith("http") && (
                            <>
                              {" "}
                              <a className="not-italic text-accent underline" href={ch.url} target="_blank" rel="noreferrer">
                                {t("sources.link")}
                              </a>
                            </>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
