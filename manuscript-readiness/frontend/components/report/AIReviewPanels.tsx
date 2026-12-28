"use client";

import type { AIReview, JournalFit, QuotedComment, ReviewerReport } from "@/lib/types";

function Quote({ c, unverified }: { c: QuotedComment; unverified: string }) {
  if (c.quote) {
    return (
      <blockquote className="mt-1 border-s-4 border-accent/40 bg-stone-50 px-3 py-1 text-sm italic text-stone-700">{c.quote}</blockquote>
    );
  }
  return c.quote_unverified ? <p className="mt-1 text-xs text-amber-800">{unverified}</p> : null;
}

function Comments({ items, unverified }: { items: QuotedComment[]; unverified: string }) {
  return (
    <ol className="list-decimal space-y-2 ps-5 text-sm">
      {items.map((c, i) => (
        <li key={i}>
          {c.text}
          <Quote c={c} unverified={unverified} />
        </li>
      ))}
    </ol>
  );
}

/** Overview: provider, what was sent, AI use and cost, method checklists, findings whose quote was not found. */
export function AIOverview({ ai }: { ai: AIReview }) {
  const L = ai.labels;
  if (!ai.available) {
    return (
      <section className="card text-sm">
        <h2 className="mb-1 text-lg font-semibold">{L.title}</h2>
        <p className="rounded bg-stone-100 p-2 text-stone-700">{ai.not_run}</p>
      </section>
    );
  }
  return (
    <section className="card space-y-2 text-sm">
      <h2 className="text-lg font-semibold">{L.title}</h2>
      <p className="text-stone-600">{ai.notice}</p>
      <dl className="grid gap-1 sm:grid-cols-[180px_1fr]">
        <dt className="text-stone-500">{L.provider}</dt>
        <dd>
          {ai.provider} · {ai.model}
        </dd>
        {ai.method_checklists && ai.method_checklists.length > 0 && (
          <>
            <dt className="text-stone-500">{L.checklists}</dt>
            <dd>{ai.method_checklists.join(", ")}</dd>
          </>
        )}
      </dl>
      {ai.unlocated?.label && <p className="rounded bg-amber-50 p-2 text-amber-900">{ai.unlocated.label}</p>}
      {ai.usage.line && <p className="text-xs text-stone-500">{ai.usage.line}</p>}
    </section>
  );
}

const FIT_TONE: Record<string, string> = {
  Strong: "bg-emerald-100 text-emerald-900",
  Moderate: "bg-amber-100 text-amber-900",
  Weak: "bg-red-100 text-red-900",
};

export function JournalFitPanel({ fit, labels }: { fit: JournalFit; labels: Record<string, string> }) {
  return (
    <section className="card space-y-2 text-sm">
      <h2 className="text-lg font-semibold">{labels.fit_title}</h2>
      {fit.status !== "done" || !fit.fit ? (
        <p className="rounded bg-stone-100 p-2 text-stone-700">
          {fit.status_label}
          {fit.reason_label && `: ${fit.reason_label}`}
        </p>
      ) : (
        <>
          <p>
            <span className={`chip text-sm ${FIT_TONE[fit.fit] ?? "bg-stone-100"}`}>{fit.fit_label}</span>
          </p>
          {fit.reasons && fit.reasons.length > 0 && (
            <div>
              <h3 className="mb-1 font-sans text-sm font-semibold">{labels.fit_reasons}</h3>
              <Comments items={fit.reasons} unverified={labels.unverified_quote} />
            </div>
          )}
          <div>
            <h3 className="mb-1 font-sans text-sm font-semibold">{labels.fit_matched}</h3>
            {fit.scope_phrases_matched && fit.scope_phrases_matched.length > 0 ? (
              <ul className="flex flex-wrap gap-1">
                {fit.scope_phrases_matched.map((p) => (
                  <li key={p} className="chip border border-accent/30 bg-white text-stone-700">
                    {p}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-stone-500">{labels.fit_none_matched}</p>
            )}
            {fit.dropped_label && <p className="mt-1 text-xs text-stone-500">{fit.dropped_label}</p>}
          </div>
          {fit.source_label && <p className="text-xs text-stone-500">{fit.source_label}</p>}
          <p className="text-xs text-stone-500">{fit.notice}</p>
        </>
      )}
    </section>
  );
}

export function ContributionPanel({ ai }: { ai: AIReview }) {
  const c = ai.contribution;
  if (!c) return null;
  const L = ai.labels;
  return (
    <section className="card space-y-2 text-sm">
      <h2 className="text-lg font-semibold">{L.contribution_title}</h2>
      <p className={c.contribution_stated ? "text-emerald-800" : "text-red-800"}>
        <span aria-hidden>{c.contribution_stated ? "✓ " : "✕ "}</span>
        {c.stated_label}
      </p>
      <p className={c.beyond_context_only ? "text-emerald-800" : "text-amber-900"}>
        <span aria-hidden>{c.beyond_context_only ? "✓ " : "! "}</span>
        {c.beyond_label}
      </p>
      {c.contribution_quote && (
        <div>
          <p className="text-xs text-stone-500">{L.contribution_where}</p>
          <blockquote className="border-s-4 border-accent/40 bg-stone-50 px-3 py-1 italic text-stone-700">
            {c.contribution_quote}
          </blockquote>
        </div>
      )}
      {c.quote_unverified && <p className="text-xs text-amber-800">{L.unverified_quote}</p>}
    </section>
  );
}

function Reviewer({ r, labels }: { r: ReviewerReport; labels: Record<string, string> }) {
  return (
    <article className="space-y-2 rounded border border-stone-200 p-3">
      <h3 className="font-sans text-sm font-semibold">{r.title}</h3>
      {r.summary && (
        <p className="text-sm">
          <strong className="font-medium">{labels.summary}: </strong>
          {r.summary}
        </p>
      )}
      {r.major.length > 0 && (
        <div>
          <h4 className="text-xs font-semibold uppercase text-stone-500">{labels.major}</h4>
          <Comments items={r.major} unverified={labels.unverified_quote} />
        </div>
      )}
      {r.minor.length > 0 && (
        <div>
          <h4 className="text-xs font-semibold uppercase text-stone-500">{labels.minor}</h4>
          <Comments items={r.minor} unverified={labels.unverified_quote} />
        </div>
      )}
    </article>
  );
}

const RISK_TONE: Record<string, string> = {
  Low: "bg-emerald-100 text-emerald-900",
  Medium: "bg-amber-100 text-amber-900",
  High: "bg-red-100 text-red-900",
};

/** C13: always shown with the label from integrity rule 4. */
export function SimulatedReviewPanel({ ai }: { ai: AIReview }) {
  const sr = ai.simulated_review;
  if (!sr) return null;
  const L = ai.labels;
  return (
    <section className="card space-y-3">
      <h2 className="text-lg font-semibold">{L.simulated_title}</h2>
      <p className="rounded border border-amber-300 bg-amber-50 p-2 text-sm font-medium text-amber-950" role="note">
        {sr.label}
      </p>
      <article className="space-y-2 rounded border border-stone-200 p-3">
        <h3 className="font-sans text-sm font-semibold">{sr.editor.title}</h3>
        <p className="text-sm">
          {L.risk}: <span className={`chip ${RISK_TONE[sr.editor.desk_reject_risk] ?? ""}`}>{sr.editor.risk_label}</span>
        </p>
        {sr.editor.reasons.length > 0 && (
          <div>
            <h4 className="text-xs font-semibold uppercase text-stone-500">{L.reasons}</h4>
            <Comments items={sr.editor.reasons} unverified={L.unverified_quote} />
          </div>
        )}
      </article>
      <div className="grid gap-3 lg:grid-cols-2">
        <Reviewer r={sr.reviewer_1} labels={L} />
        <Reviewer r={sr.reviewer_2} labels={L} />
      </div>
    </section>
  );
}
