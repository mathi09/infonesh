"use client";

import { useMemo, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Issue } from "@/lib/types";
import { SeverityChip, Tag } from "@/components/Chips";
import { SourceRef } from "@/components/SourceRef";

function IssueCard({ issue, runId, onChange }: { issue: Issue; runId: string; onChange: () => void }) {
  const { t, locale } = useI18n();
  const [reason, setReason] = useState("");
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function setStatus(status: string, why?: string) {
    try {
      await api.patch(`/api/runs/${runId}/issues/${issue.id}`, { status, reason: why ?? null });
      setAsking(false);
      onChange();
    } catch (e) {
      setError(errorText(e, locale));
    }
  }

  const prov = issue.profile_provenance;
  return (
    <li className={`card space-y-2 ${issue.status !== "Open" ? "opacity-60" : ""}`}>
      <div className="flex flex-wrap items-center gap-2">
        <SeverityChip severity={issue.severity} label={issue.severity_label} />
        <h3 className="font-sans text-sm font-semibold">{issue.title}</h3>
        <span className="ml-auto flex flex-wrap gap-1">
          <Tag>{issue.module_name}</Tag>
          <Tag>
            {t("report.evidence")}: {issue.evidence_label}
          </Tag>
          {issue.certainty !== "Confirmed" && <Tag>{issue.certainty_label}</Tag>}
          {issue.status !== "Open" && <Tag>{issue.status_label}</Tag>}
        </span>
      </div>
      <p className="text-sm">{issue.problem}</p>
      {issue.location.quote && (
        <blockquote className="border-l-4 border-accent/40 bg-stone-50 px-3 py-1.5 text-sm break-words italic text-stone-700">
          {issue.location.quote}
          <span className="ml-2 not-italic text-xs text-stone-400">({issue.section_name})</span>
        </blockquote>
      )}
      {!issue.location.quote && issue.section_name && (
        <p className="text-xs text-stone-500">
          {t("report.location")}: {issue.section_name}
        </p>
      )}
      {issue.why_it_matters && (
        <p className="text-sm text-stone-600">
          <strong className="font-medium">{t("report.why")}: </strong>
          {issue.why_it_matters}
        </p>
      )}
      {issue.suggested_fix && (
        <p className="text-sm text-stone-600">
          <strong className="font-medium">{t("report.fix")}: </strong>
          {issue.suggested_fix}
        </p>
      )}
      {issue.suggested_rewrite && (
        <div className="rounded border border-dashed border-accent/40 bg-white p-2 text-sm">
          <p className="text-xs text-stone-500">{issue.suggested_rewrite_label}</p>
          <p className="text-stone-800">{issue.suggested_rewrite}</p>
        </div>
      )}
      {issue.prompt_version && <p className="text-xs text-stone-400">{t("report.prompt_version", { version: issue.prompt_version })}</p>}
      {prov?.method && (
        <p className="text-xs text-stone-400">
          {t("report.requirement_source")}: {t(`method.${prov.method}`)}
          {prov.url && (
            <>
              {" "}
              · <SourceRef url={prov.url} />
            </>
          )}
          {prov.retrieved_at && ` · ${prov.retrieved_at.slice(0, 10)}`}
        </p>
      )}
      {issue.ignore_reason && <p className="text-xs text-stone-500">“{issue.ignore_reason}”</p>}
      {error && <p className="text-xs text-red-700">{error}</p>}
      <div className="flex flex-wrap gap-2">
        {issue.status === "Open" ? (
          <>
            <button className="btn-quiet" onClick={() => setAsking(!asking)}>
              {t("report.ignore")}
            </button>
            <button className="btn-quiet" onClick={() => setStatus("Fixed")}>
              {t("report.mark_fixed")}
            </button>
          </>
        ) : (
          <button className="btn-quiet" onClick={() => setStatus("Open")}>
            {t("report.reopen")}
          </button>
        )}
      </div>
      {asking && (
        <div className="flex gap-2">
          <input className="input" placeholder={t("report.ignore_reason")} value={reason} onChange={(e) => setReason(e.target.value)} />
          <button className="btn" disabled={!reason.trim()} onClick={() => setStatus("Ignored", reason.trim())}>
            {t("common.save")}
          </button>
        </div>
      )}
    </li>
  );
}

export function IssueList({ issues, runId, onChange }: { issues: Issue[]; runId: string; onChange: () => void }) {
  const { t } = useI18n();
  const [severity, setSeverity] = useState("");
  const [module, setModule] = useState("");
  const [section, setSection] = useState("");
  const [status, setStatus] = useState("");

  const options = useMemo(() => {
    const uniq = <K extends keyof Issue>(k: K, label: keyof Issue) => {
      const m = new Map<string, string>();
      issues.forEach((i) => m.set(String(i[k] ?? ""), String(i[label] ?? i[k] ?? "")));
      return [...m.entries()].filter(([v]) => v);
    };
    return {
      severity: uniq("severity", "severity_label"),
      module: uniq("module", "module_name"),
      section: issues
        .map((i) => [i.location.section ?? "", i.section_name] as [string, string])
        .filter(([v], idx, arr) => v && arr.findIndex(([x]) => x === v) === idx),
      status: uniq("status", "status_label"),
    };
  }, [issues]);

  const shown = issues.filter(
    (i) =>
      (!severity || i.severity === severity) &&
      (!module || i.module === module) &&
      (!section || i.location.section === section) &&
      (!status || i.status === status),
  );

  const select = (label: string, value: string, set: (v: string) => void, opts: [string, string][]) => (
    <label className="flex max-w-full min-w-0 items-center gap-1 text-sm">
      <span className="text-stone-500">{label}</span>
      <select
        className="min-w-0 max-w-[14rem] rounded border border-stone-300 px-2 py-1"
        value={value}
        onChange={(e) => set(e.target.value)}
      >
        <option value="">{t("report.all")}</option>
        {opts.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
    </label>
  );

  return (
    <section className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold">
          {t("report.issues")} <span className="text-sm font-normal text-stone-500">({t("report.issue_count", { n: shown.length })})</span>
        </h2>
        <div className="ml-auto flex min-w-0 max-w-full flex-wrap gap-3">
          {select(t("report.filter_severity"), severity, setSeverity, options.severity)}
          {select(t("report.filter_module"), module, setModule, options.module)}
          {select(t("report.filter_section"), section, setSection, options.section)}
          {select(t("report.filter_status"), status, setStatus, options.status)}
        </div>
      </div>
      <ul className="space-y-3">
        {shown.map((i) => (
          <IssueCard key={i.id} issue={i} runId={runId} onChange={onChange} />
        ))}
      </ul>
    </section>
  );
}
