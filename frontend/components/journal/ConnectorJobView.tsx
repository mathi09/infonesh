"use client";

import { useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ConnectorJob, JobStep } from "@/lib/types";
import { StatusChip } from "@/components/Chips";

const FINISHED = new Set(["done", "failed"]);

/** Polls a connector job until it finishes. */
export function useConnectorJob(initial: ConnectorJob | null, onFinished?: (job: ConnectorJob) => void) {
  const { locale } = useI18n();
  const [job, setJob] = useState<ConnectorJob | null>(initial);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => setJob(initial), [initial]);

  useEffect(() => {
    if (!job || FINISHED.has(job.status)) return;
    let alive = true;
    const timer = setTimeout(async () => {
      try {
        const next = await api.get<ConnectorJob>(`/api/journals/jobs/${job.id}`);
        if (!alive) return;
        setJob(next);
        if (FINISHED.has(next.status)) onFinished?.(next);
      } catch (e) {
        if (alive) setError(errorText(e, locale));
      }
    }, 1200);
    return () => {
      alive = false;
      clearTimeout(timer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job, locale]);

  return { job, error };
}

function stepDetail(s: JobStep, t: (k: string, p?: Record<string, string | number>) => string): string {
  const parts: string[] = [];
  if (typeof s.adapter === "string") parts.push(s.adapter);
  if (typeof s.url === "string") parts.push(s.url);
  if (typeof s.pages === "number") parts.push(t("connector.pages_n", { n: s.pages }));
  if (typeof s.words === "number" && s.words > 0) parts.push(`${s.words.toLocaleString()} ${t("common.words")}`);
  if (typeof s.values === "number") parts.push(t("connector.values_n", { n: s.values }));
  if (typeof s.dropped === "number" && s.dropped > 0) parts.push(t("connector.dropped_n", { n: s.dropped }));
  if (typeof s.reason === "string") parts.push(s.reason.startsWith("ai.") ? t(`ai_reason.${s.reason.slice(3)}`) : s.reason);
  if (Array.isArray(s.blocked) && s.blocked.length > 0) parts.push(t("connector.blocked_sites", { sites: s.blocked.join(", ") }));
  return parts.join(" · ");
}

const STEP_TONE: Record<string, string> = {
  ok: "done",
  done: "done",
  found: "done",
  matched: "done",
  connected: "done",
  partial: "running",
  skipped_unchanged: "done",
  not_listed: "queued",
  not_found: "queued",
  none: "queued",
  unresolved: "queued",
  no_homepage: "queued",
  not_available: "not_available",
  not_accessible: "failed",
  blocked: "failed",
  bot_challenge: "failed",
  captcha: "failed",
  login_wall: "failed",
  robots_disallowed: "failed",
  rate_limited: "failed",
  timeout: "failed",
  too_large: "failed",
  error: "failed",
};

/** The steps of a connector job: identity, DOAJ, adapter, each page fetched, indexing, extraction. */
export function ConnectorJobView({ job, compact = false }: { job: ConnectorJob; compact?: boolean }) {
  const { t } = useI18n();
  const running = !FINISHED.has(job.status);
  const outcome = job.outcome ?? (job.status === "failed" ? "failed" : null);
  const steps = compact ? job.steps.filter((s) => s.step !== "fetch") : job.steps;
  return (
    <div className="space-y-2 text-sm">
      <p className="flex flex-wrap items-center gap-2">
        <StatusChip status={job.status} label={t(`connector.job_status.${job.status}`)} />
        {outcome && <span className="font-medium">{t(`connector.outcome.${outcome}`)}</span>}
        {job.error_key && <span className="text-red-700">{t(`connector.error.${job.error_key.split(".").pop()}`)}</span>}
        {running && <span className="text-stone-500">{t("connector.working")}</span>}
      </p>
      <ol className="space-y-1">
        {steps.map((s, i) => (
          <li key={i} className="flex flex-wrap items-baseline gap-2">
            <StatusChip status={STEP_TONE[s.status] ?? "queued"} label={t(`connector.step_status.${s.status}`)} />
            <span className="font-medium">{t(`connector.step.${s.step}`)}</span>
            <span className="break-all text-xs text-stone-500">{stepDetail(s, t)}</span>
          </li>
        ))}
      </ol>
    </div>
  );
}
