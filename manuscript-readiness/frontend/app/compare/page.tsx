"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useMemo, useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { SeverityChip } from "@/components/Chips";
import type { ComparedIssue, JournalVersionComparison, ScoreDelta, VersionComparison, VersionGroup } from "@/lib/types";

const DIRECTION_STYLE: Record<string, string> = {
  up: "bg-emerald-100 text-emerald-800",
  down: "bg-red-100 text-red-800",
  same: "bg-stone-100 text-stone-700",
  unknown: "bg-stone-100 text-stone-500",
};

function fmt(n: number | null): string {
  return n === null ? "–" : n.toFixed(1);
}

function DeltaChip({ d }: { d: ScoreDelta }) {
  const { t } = useI18n();
  const sign = d.change !== null && d.change > 0 ? "+" : "";
  return (
    <span className={`chip whitespace-nowrap ${DIRECTION_STYLE[d.direction]}`}>
      {t(`compare.direction.${d.direction}`)}
      {d.change !== null && d.direction !== "same" && ` ${sign}${d.change.toFixed(1)}`}
    </span>
  );
}

type ReviewOption = { runId: string; label: string; versionNo: number };

function CompareVersions() {
  const { t, locale } = useI18n();
  const router = useRouter();
  const params = useSearchParams();
  const [groups, setGroups] = useState<VersionGroup[] | null>(null);
  const [group, setGroup] = useState<string>("");
  const [earlier, setEarlier] = useState(params.get("earlier") ?? "");
  const [later, setLater] = useState(params.get("later") ?? "");
  const [result, setResult] = useState<VersionComparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<VersionGroup[]>("/api/versions")
      .then((g) => {
        setGroups(g);
        const fromUrl = params.get("later");
        const match = fromUrl && g.find((x) => x.versions.some((v) => v.runs.some((r) => r.run_id === fromUrl)));
        setGroup(match ? match.version_group_id : (g.find((x) => x.versions.flatMap((v) => v.runs).length > 1)?.version_group_id ?? ""));
      })
      .catch((e) => setError(errorText(e, locale)));
    // The URL is read once, when the page opens.
  }, [locale]);

  const options: ReviewOption[] = useMemo(() => {
    const g = groups?.find((x) => x.version_group_id === group);
    if (!g) return [];
    return g.versions.flatMap((v) =>
      v.runs.map((r) => ({
        runId: r.run_id,
        versionNo: v.version_no,
        label: `${t("compare.review_option", { v: v.version_no, date: formatDate(r.created_at, locale) })}${v.deleted ? ` (${t("compare.deleted")})` : ""}: ${r.journals
          .map((j) => j.journal_name)
          .join(", ")}`,
      })),
    );
  }, [groups, group, t, locale]);

  // Default to the two most recent reviews of the chosen manuscript.
  useEffect(() => {
    if (options.length < 2) return;
    setEarlier((cur) => (options.some((o) => o.runId === cur) ? cur : options[options.length - 2].runId));
    setLater((cur) => (options.some((o) => o.runId === cur) ? cur : options[options.length - 1].runId));
  }, [options]);

  async function compare(e?: string, l?: string) {
    const a = e ?? earlier;
    const b = l ?? later;
    if (!a || !b) return;
    setBusy(true);
    setError(null);
    try {
      const res = await api.get<VersionComparison>(`/api/versions/compare?earlier=${a}&later=${b}&lang=${locale}`);
      setResult(res);
      router.replace(`/compare?earlier=${a}&later=${b}`);
    } catch (err) {
      setError(errorText(err, locale));
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  // Opened from a review page with both reviews named: compare straight away.
  useEffect(() => {
    const a = params.get("earlier");
    const b = params.get("later");
    if (a && b) compare(a, b);
  }, [locale]);

  const withReviews = groups?.filter((g) => g.versions.some((v) => v.runs.length > 0)) ?? [];
  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">{t("compare.title")}</h1>
      <p className="max-w-3xl text-sm text-stone-600">{t("compare.intro")}</p>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      {groups && withReviews.length === 0 && <p className="text-stone-600">{t("compare.none")}</p>}
      {withReviews.length > 0 && (
        <section className="card grid gap-3 md:grid-cols-[1fr_1fr_1fr_auto] md:items-end">
          <label className="text-sm">
            <span className="mb-1 block font-medium">{t("compare.manuscript")}</span>
            <select className="input" value={group} onChange={(e) => setGroup(e.target.value)}>
              {withReviews.map((g) => (
                <option key={g.version_group_id} value={g.version_group_id}>
                  {g.filename} ({t("run.version", { n: g.versions[g.versions.length - 1].version_no })})
                </option>
              ))}
            </select>
          </label>
          {(["earlier", "later"] as const).map((side) => (
            <label key={side} className="text-sm">
              <span className="mb-1 block font-medium">{t(`compare.${side}`)}</span>
              <select
                className="input"
                value={side === "earlier" ? earlier : later}
                onChange={(e) => (side === "earlier" ? setEarlier : setLater)(e.target.value)}
              >
                <option value="">{t("compare.choose")}</option>
                {options.map((o) => (
                  <option key={o.runId} value={o.runId}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
          ))}
          <button className="btn" disabled={busy || !earlier || !later || earlier === later} onClick={() => compare()}>
            {t("compare.run")}
          </button>
          {options.length < 2 && <p className="text-sm text-stone-500 md:col-span-4">{t("compare.need_two")}</p>}
        </section>
      )}

      {result && <ComparisonResult data={result} />}
    </div>
  );
}

function ComparisonResult({ data }: { data: VersionComparison }) {
  const { t } = useI18n();
  return (
    <div className="space-y-5">
      <section className="rounded-lg bg-stone-100 p-4 text-sm text-stone-700">
        <ul className="list-disc space-y-1 ps-5">
          {data.notices.map((n) => (
            <li key={n}>{n}</li>
          ))}
          {data.only_in_earlier.length > 0 && <li>{t("compare.journal_only_earlier", { names: data.only_in_earlier.join(", ") })}</li>}
          {data.only_in_later.length > 0 && <li>{t("compare.journal_only_later", { names: data.only_in_later.join(", ") })}</li>}
        </ul>
      </section>
      {data.journals.map((j) => (
        <JournalComparison key={j.profile_id} j={j} data={data} />
      ))}
    </div>
  );
}

function JournalComparison({ j, data }: { j: JournalVersionComparison; data: VersionComparison }) {
  const { t } = useI18n();
  const groups: { key: "fixed" | "still_open" | "new"; tone: string }[] = [
    { key: "new", tone: "border-red-200" },
    { key: "still_open", tone: "border-amber-200" },
    { key: "fixed", tone: "border-emerald-200" },
  ];
  return (
    <section className="card space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">{j.journal_name}</h2>
        <span className="text-sm text-stone-600">{j.summary}</span>
      </div>
      {j.notes.length > 0 && (
        <ul className="list-disc ps-5 text-sm text-amber-900">
          {j.notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}
      <div className="grid gap-4 lg:grid-cols-[minmax(0,18rem)_1fr]">
        <div className="space-y-2">
          <p className="text-sm text-stone-500">{t("compare.score")}</p>
          <p className="text-3xl font-semibold">
            <span className="text-stone-400">{fmt(j.score.before)}</span>{" "}
            <span aria-hidden="true" className="inline-block rtl:-scale-x-100">
              {"→"}
            </span>{" "}
            <span className="sr-only">{t("compare.after")}</span>
            {fmt(j.score.after)}
          </p>
          <DeltaChip d={j.score} />
          <div className="flex gap-3 pt-2 text-sm">
            <Link className="text-accent underline" href={`/runs/${data.earlier.run_id}`}>
              {t("compare.earlier")}
            </Link>
            <Link className="text-accent underline" href={`/runs/${data.later.run_id}`}>
              {t("compare.later")}
            </Link>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-start text-sm">
            <thead className="text-stone-500">
              <tr>
                <th className="py-1 pe-3 font-medium">{t("compare.category")}</th>
                <th className="py-1 pe-3 text-end font-medium">{t("compare.before")}</th>
                <th className="py-1 pe-3 text-end font-medium">{t("compare.after")}</th>
                <th className="py-1 font-medium">{t("compare.change")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {j.categories.map((c) => (
                <tr key={c.category}>
                  <td className="py-1.5 pe-3">{c.label}</td>
                  <td className="py-1.5 pe-3 text-end tabular-nums text-stone-500">{fmt(c.before)}</td>
                  <td className="py-1.5 pe-3 text-end tabular-nums">{fmt(c.after)}</td>
                  <td className="py-1.5">
                    <DeltaChip d={c} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        {groups.map(({ key, tone }) => (
          <div key={key} className={`min-w-0 rounded-md border ${tone} p-3`}>
            <h3 className="mb-2 font-semibold">
              {data.labels[key]} <span className="text-stone-500">({j.counts[key]})</span>
            </h3>
            {j[key].length === 0 ? <p className="text-sm text-stone-500">{t("compare.none_in_group")}</p> : <IssueGroup issues={j[key]} />}
          </div>
        ))}
      </div>
    </section>
  );
}

const SEVERITY_ORDER: Record<string, number> = { Critical: 0, Major: 1, Minor: 2, Suggestion: 3 };
const SHOWN = 6;

/** Most serious first; long groups are folded so the three groups stay side by side. */
function IssueGroup({ issues }: { issues: ComparedIssue[] }) {
  const { t } = useI18n();
  const [all, setAll] = useState(false);
  const sorted = [...issues].sort((a, b) => (SEVERITY_ORDER[a.severity] ?? 9) - (SEVERITY_ORDER[b.severity] ?? 9));
  const shown = all ? sorted : sorted.slice(0, SHOWN);
  return (
    <>
      <ul className="space-y-2">
        {shown.map((i) => (
          <IssueLine key={i.id} issue={i} />
        ))}
      </ul>
      {sorted.length > SHOWN && (
        <button className="mt-2 text-sm text-accent underline" onClick={() => setAll(!all)}>
          {all ? t("compare.show_fewer") : t("compare.show_all", { n: sorted.length })}
        </button>
      )}
    </>
  );
}

function IssueLine({ issue }: { issue: ComparedIssue }) {
  const { t } = useI18n();
  return (
    <li className="text-sm">
      <div className="flex flex-wrap items-center gap-1.5">
        <SeverityChip severity={issue.severity} label={issue.severity_label} />
        <span className="font-medium">{issue.title}</span>
      </div>
      <p className="text-stone-600">{issue.problem}</p>
      {issue.location.quote && <q className="block truncate italic text-stone-500">{issue.location.quote}</q>}
      {issue.earlier_status === "Ignored" && (
        <p className="text-xs text-stone-500">{t("compare.was_ignored", { reason: issue.earlier_ignore_reason ?? "" })}</p>
      )}
      {issue.details_changed && <p className="text-xs text-stone-500">{t("compare.details_changed")}</p>}
    </li>
  );
}

export default function Page() {
  return (
    <Suspense>
      <CompareVersions />
    </Suspense>
  );
}
