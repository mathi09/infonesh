"use client";

import { useI18n } from "@/lib/i18n";
import type { Report } from "@/lib/types";
import { SeverityChip } from "@/components/Chips";
import { ChecklistPanel } from "./ChecklistPanel";
import { AIOverview, ContributionPanel, JournalFitPanel, SimulatedReviewPanel } from "./AIReviewPanels";
import { CompliancePanel } from "./CompliancePanel";
import { GoldenThreadMatrix } from "./GoldenThreadMatrix";
import { IssueList } from "./IssueList";
import { JournalPanel } from "./JournalPanel";
import { ProgressList } from "./ProgressList";
import { ReferenceStats } from "./ReferenceStats";
import { ReferenceVerificationPanel } from "./ReferenceVerificationPanel";
import { ScorePanel } from "./ScorePanel";
import { StructurePanel } from "./StructurePanel";

export function ReportView({ report, runId, onChange }: { report: Report; runId: string; onChange: () => void }) {
  const { t } = useI18n();
  const ai = report.ai_review;
  return (
    <div className="space-y-5">
      <section className="card border-red-200">
        <h2 className="mb-2 text-lg font-semibold text-red-800">{t("report.fix_first")}</h2>
        {report.fix_before_submitting.length === 0 ? (
          <p className="text-sm text-stone-600">{t("report.fix_first_empty")}</p>
        ) : (
          <ul className="space-y-1 text-sm">
            {report.fix_before_submitting.map((i) => (
              <li key={i.id} className="flex items-start gap-2">
                <SeverityChip severity={i.severity} label={i.severity_label} />
                <span>
                  <strong className="font-medium">{i.title}.</strong> {i.problem}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="grid gap-5 lg:grid-cols-2">
        <JournalPanel journal={report.journal} />
        <ScorePanel score={report.score} />
      </div>

      <CompliancePanel rows={report.compliance} />

      {ai && <AIOverview ai={ai} />}
      {ai?.golden_thread && (
        <GoldenThreadMatrix
          data={ai.golden_thread}
          title={ai.labels.golden_thread_title}
          intro={ai.labels.golden_thread_intro}
          unverifiedLabel={ai.labels.unverified_quote}
        />
      )}
      {ai && (
        <div className="grid gap-5 lg:grid-cols-2">
          <JournalFitPanel fit={ai.journal_fit} labels={ai.labels} />
          <ContributionPanel ai={ai} />
        </div>
      )}

      <IssueList issues={report.issues} runId={runId} onChange={onChange} />

      {ai && <SimulatedReviewPanel ai={ai} />}

      {report.checklist && <ChecklistPanel checklist={report.checklist} runId={runId} targetId={report.target_id} onChange={onChange} />}

      {report.reference_verification && <ReferenceVerificationPanel data={report.reference_verification} />}
      {report.reference_stats && <ReferenceStats stats={report.reference_stats} />}

      <div className="grid gap-5 lg:grid-cols-2">
        {report.structure && <StructurePanel structure={report.structure} />}
        <section className="card">
          <h2 className="mb-2 text-lg font-semibold">{t("run.progress")}</h2>
          <ProgressList progress={report.progress} />
        </section>
      </div>

      {report.not_available.length > 0 && (
        <section className="card text-sm">
          <h2 className="mb-2 text-lg font-semibold">{t("report.not_available")}</h2>
          <ul className="grid gap-1 sm:grid-cols-2">
            {report.not_available.map((f) => (
              <li key={f.feature} className="text-stone-600">
                {f.label} <span className="text-xs text-stone-400">({t("common.planned_phase", { phase: f.phase })})</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="rounded-lg bg-stone-100 p-4 text-xs text-stone-600">
        <h2 className="mb-1 font-sans text-sm font-semibold">{t("report.notices")}</h2>
        <ul className="list-disc space-y-1 ps-5">
          {report.notices.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
