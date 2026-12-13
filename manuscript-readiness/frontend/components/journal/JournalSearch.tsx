"use client";

import { useEffect, useRef, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ConnectorJob, JournalCandidate, SearchResult } from "@/lib/types";

export interface Connected {
  profileId: string;
  journalName: string;
  job: ConnectorJob | null;
  created: boolean;
}

const WARNING_TONE: Record<string, string> = {
  similar_names: "bg-amber-100 text-amber-900",
  suspected_hijacked: "bg-red-100 text-red-800",
  no_issn: "bg-stone-100 text-stone-700",
};

/** Search by title or ISSN (Crossref and OpenAlex). The user always chooses; similar names are all listed. */
export function JournalSearch({
  disabled,
  onConnected,
  onUseExisting,
}: {
  disabled: boolean;
  onConnected: (c: Connected) => void;
  onUseExisting: (profileId: string, journalName: string) => void;
}) {
  const { t, locale } = useI18n();
  const [q, setQ] = useState("");
  const [result, setResult] = useState<SearchResult | null>(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [homepage, setHomepage] = useState<Record<number, string>>({});
  const [connecting, setConnecting] = useState<number | null>(null);
  const seq = useRef(0);

  useEffect(() => {
    const query = q.trim();
    if (query.length < 3 || disabled) {
      setResult(null);
      return;
    }
    const mine = ++seq.current;
    const timer = setTimeout(async () => {
      setSearching(true);
      setError(null);
      try {
        const r = await api.get<SearchResult>(`/api/journals/search?q=${encodeURIComponent(query)}`);
        if (mine === seq.current) setResult(r);
      } catch (e) {
        if (mine === seq.current) setError(errorText(e, locale));
      } finally {
        if (mine === seq.current) setSearching(false);
      }
    }, 600);
    return () => clearTimeout(timer);
  }, [q, disabled, locale]);

  async function connect(c: JournalCandidate, i: number) {
    setConnecting(i);
    setError(null);
    try {
      const r = await api.post<{ profile_id: string; created: boolean; job: ConnectorJob | null }>("/api/journals/connect", {
        candidate: {
          title: c.title,
          publisher: c.publisher,
          issn_print: c.issn_print,
          issn_online: c.issn_online,
          issn_l: c.issn_l,
          homepage_url: c.homepage_url,
          openalex_id: c.openalex_id,
        },
        user_homepage: homepage[i]?.trim() || null,
      });
      onConnected({ profileId: r.profile_id, journalName: c.title ?? "", job: r.job, created: r.created });
    } catch (e) {
      setError(errorText(e, locale));
    } finally {
      setConnecting(null);
    }
  }

  return (
    <div className="space-y-3">
      <label className="block">
        <span className="label">{t("search.label")}</span>
        <input
          className="input"
          value={q}
          disabled={disabled}
          placeholder={t("search.placeholder")}
          onChange={(e) => setQ(e.target.value)}
        />
        <span className="text-xs text-stone-500">{t("search.hint")}</span>
      </label>
      {searching && <p className="text-sm text-stone-500">{t("search.searching")}</p>}
      {error && <p className="rounded bg-red-50 p-2 text-sm text-red-800">{error}</p>}
      {result && result.candidates.length === 0 && <p className="text-sm text-stone-600">{t("search.none")}</p>}
      {result?.must_choose && (
        <p className="rounded bg-amber-50 p-3 text-sm text-amber-900" role="note">
          {t("search.must_choose")}
        </p>
      )}
      {result && result.candidates.length > 0 && (
        <ul className="space-y-2">
          {result.candidates.map((c, i) => (
            <li key={`${c.issns.join("-")}-${i}`} className="rounded-md border border-stone-200 p-3 text-sm">
              <div className="flex flex-wrap items-start gap-2">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{c.title ?? t("common.not_provided")}</p>
                  <p className="text-stone-600">
                    {c.publisher ?? t("common.not_provided")} · {t("search.issn")}{" "}
                    {[c.issn_print && `${c.issn_print} (${t("search.print")})`, c.issn_online && `${c.issn_online} (${t("search.online")})`]
                      .filter(Boolean)
                      .join(", ") ||
                      c.issns.join(", ") ||
                      t("common.not_provided")}
                  </p>
                  <p className="text-xs text-stone-500">
                    {c.homepage_url ? (
                      <a className="break-all text-accent underline" href={c.homepage_url} target="_blank" rel="noreferrer">
                        {c.homepage_url}
                      </a>
                    ) : (
                      t("search.no_homepage")
                    )}
                    {" · "}
                    {t("search.open_access")}: {c.is_oa === null ? t("search.not_checked") : c.is_oa ? t("common.yes") : t("common.no")}
                    {c.is_in_doaj && ` · ${t("search.in_doaj")}`}
                    {" · "}
                    {t("search.found_in", { sources: c.sources.map((s) => t(`search.source.${s}`)).join(", ") })}
                  </p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {c.warnings.map((w) => (
                      <span key={w} className={`chip ${WARNING_TONE[w] ?? "bg-stone-100"}`}>
                        {t(`search.warning.${w}`)}
                      </span>
                    ))}
                    {c.existing_profile_id && (
                      <span className="chip bg-emerald-100 text-emerald-800">
                        {c.existing_profile_shared ? t("search.in_library") : t("search.have_profile")}
                      </span>
                    )}
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1">
                  {c.existing_profile_id ? (
                    <button className="btn" onClick={() => onUseExisting(c.existing_profile_id!, c.title ?? "")}>
                      {t("search.use_existing")}
                    </button>
                  ) : (
                    <button className="btn" disabled={connecting !== null || c.issns.length === 0} onClick={() => connect(c, i)}>
                      {connecting === i ? t("search.connecting") : t("search.connect")}
                    </button>
                  )}
                </div>
              </div>
              {!c.existing_profile_id && (
                <details className="mt-2 text-xs">
                  <summary className="cursor-pointer text-stone-600">{t("search.homepage_check")}</summary>
                  <label className="mt-1 block">
                    <span className="text-stone-600">{t("search.homepage_check_hint")}</span>
                    <input
                      className="input mt-1"
                      placeholder="https://"
                      value={homepage[i] ?? ""}
                      onChange={(e) => setHomepage({ ...homepage, [i]: e.target.value })}
                    />
                  </label>
                </details>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
