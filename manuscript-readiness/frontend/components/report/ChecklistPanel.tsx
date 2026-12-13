"use client";

import { useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { Checklist, ChecklistItem } from "@/lib/types";

const STATUS_STYLE: Record<string, string> = {
  found: "bg-emerald-50 text-emerald-800",
  missing: "bg-red-50 text-red-800",
  not_found: "bg-amber-50 text-amber-800",
  review: "bg-amber-50 text-amber-800",
  prepare: "bg-sky-50 text-sky-800",
  none_marked: "bg-stone-100 text-stone-700",
  not_applicable: "bg-stone-100 text-stone-600",
};

/** Pre-submission checklist: what was found in the manuscript, what to prepare, and the author's own ticks. */
export function ChecklistPanel({
  checklist,
  runId,
  targetId,
  onChange,
}: {
  checklist: Checklist;
  runId: string;
  targetId: string;
  onChange: () => void;
}) {
  const { t } = useI18n();
  if (!checklist.available) {
    return (
      <section className="card">
        <h2 className="mb-2 text-lg font-semibold">{checklist.title}</h2>
        <p className="text-sm text-stone-600">{checklist.reason_label}</p>
      </section>
    );
  }
  return (
    <section className="card">
      <div className="mb-2 flex flex-wrap items-baseline gap-3">
        <h2 className="text-lg font-semibold">{checklist.title}</h2>
        <span className="text-sm text-stone-500">{checklist.progress_label}</span>
      </div>
      <p className="mb-4 text-sm text-stone-600">{checklist.intro}</p>
      <ul className="divide-y divide-stone-100">
        {checklist.items.map((item) => (
          <ChecklistRow key={item.id} item={item} checklist={checklist} runId={runId} targetId={targetId} onChange={onChange} t={t} />
        ))}
      </ul>
    </section>
  );
}

function ChecklistRow({
  item,
  checklist,
  runId,
  targetId,
  onChange,
  t,
}: {
  item: ChecklistItem;
  checklist: Checklist;
  runId: string;
  targetId: string;
  onChange: () => void;
  t: (k: string, p?: Record<string, string | number>) => string;
}) {
  const { locale } = useI18n();
  const [done, setDone] = useState(item.done);
  const [note, setNote] = useState(item.note);
  const [state, setState] = useState<"idle" | "saving" | "saved">("idle");
  const [error, setError] = useState<string | null>(null);

  async function save(nextDone: boolean, nextNote: string) {
    setState("saving");
    setError(null);
    try {
      await api.patch(`/api/runs/${runId}/checklist`, { target_id: targetId, item: item.id, done: nextDone, note: nextNote });
      setState("saved");
      onChange();
    } catch (e) {
      setError(errorText(e, locale));
      setState("idle");
    }
  }

  const id = `check-${item.id}`;
  return (
    <li className="py-3">
      <div className="flex flex-wrap items-start gap-3">
        <input
          id={id}
          type="checkbox"
          className="mt-1 h-4 w-4 accent-accent"
          checked={done}
          onChange={(e) => {
            setDone(e.target.checked);
            save(e.target.checked, note);
          }}
        />
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor={id} className="font-medium">
              {item.label}
            </label>
            <span className={`chip ${STATUS_STYLE[item.status] ?? "bg-stone-100 text-stone-700"}`}>{item.status_label}</span>
          </div>
          <p className="text-sm text-stone-600">{item.required_label}</p>
          {item.guidance && <p className="text-sm text-stone-700">{item.guidance}</p>}
          {item.points.length > 0 && (
            <ul className="list-disc space-y-1 ps-5 text-sm text-stone-700">
              {item.points.map((p, i) => (
                <li key={i}>
                  {p.text}
                  {p.quote && <q className="ms-1 italic text-stone-500">{p.quote}</q>}
                </li>
              ))}
            </ul>
          )}
          {item.details.length > 0 && (
            <ul className="list-disc space-y-1 ps-5 text-sm text-stone-700">
              {item.details.map((d, i) => (
                <li key={i}>{d}</li>
              ))}
            </ul>
          )}
          {item.quote && (
            <details className="text-sm">
              <summary className="cursor-pointer text-stone-500">{t("checklist.show_quote")}</summary>
              <blockquote className="mt-1 border-s-2 border-stone-300 ps-3 italic text-stone-600">{item.quote}</blockquote>
            </details>
          )}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <label className="sr-only" htmlFor={`${id}-note`}>
              {checklist.note_label}
            </label>
            <input
              id={`${id}-note`}
              className="min-w-0 flex-1 rounded border border-stone-300 px-2 py-1 text-sm"
              placeholder={checklist.note_label}
              maxLength={1000}
              value={note}
              onChange={(e) => {
                setNote(e.target.value);
                setState("idle");
              }}
            />
            <button className="btn-quiet text-sm" disabled={state === "saving" || note === item.note} onClick={() => save(done, note)}>
              {t("checklist.save_note")}
            </button>
            {state === "saved" && (
              <span className="text-xs text-emerald-700" role="status">
                {t("checklist.saved")}
              </span>
            )}
          </div>
          {error && <p className="text-sm text-red-700">{error}</p>}
        </div>
      </div>
    </li>
  );
}
