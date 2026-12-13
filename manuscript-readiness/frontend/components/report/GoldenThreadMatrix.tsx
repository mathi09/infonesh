"use client";

import { useState } from "react";
import type { GoldenThread, ThreadCell } from "@/lib/types";

/** Status of a step: colour, border and an icon, so the state never depends on colour alone. */
const CELL: Record<ThreadCell["status"], { box: string; icon: string }> = {
  clear: { box: "border-emerald-600 bg-emerald-50 text-emerald-950", icon: "✓" },
  weak: { box: "border-amber-500 bg-amber-50 text-amber-950", icon: "!" },
  missing: { box: "border-red-600 bg-red-50 text-red-950 border-2", icon: "✕" },
  not_applicable: { box: "border-stone-300 bg-stone-50 text-stone-500", icon: "–" },
  not_assessed: { box: "border-dashed border-stone-300 bg-white text-stone-400", icon: "?" },
};

function Link({ cell }: { cell: ThreadCell }) {
  if (cell.link_to_next === "none") return <span className="w-5 shrink-0" aria-hidden />;
  const style =
    cell.link_to_next === "broken" ? "text-red-600 font-bold" : cell.link_to_next === "weak" ? "text-amber-600" : "text-stone-400";
  const glyph = cell.link_to_next === "broken" ? "✕" : cell.link_to_next === "weak" ? "⇢" : "→";
  return (
    <span
      className={`flex w-5 shrink-0 items-center justify-center text-base rtl:-scale-x-100 ${style}`}
      title={cell.link_label}
      aria-label={cell.link_label}
    >
      {glyph}
    </span>
  );
}

function Detail({ cell, unverifiedLabel }: { cell: ThreadCell; unverifiedLabel: string }) {
  return (
    <div className="mt-2 space-y-1 rounded border border-stone-200 bg-white p-3 text-sm">
      <p>
        <strong className="font-semibold">{cell.stage_label}</strong> · {cell.status_label}
        {cell.link_to_next !== "none" && <span className="text-stone-500"> · {cell.link_label}</span>}
      </p>
      {cell.summary && <p>{cell.summary}</p>}
      {cell.quote && (
        <blockquote className="border-s-4 border-accent/40 bg-stone-50 px-3 py-1 italic text-stone-700">{cell.quote}</blockquote>
      )}
      {cell.quote_unverified && <p className="text-xs text-amber-800">{unverifiedLabel}</p>}
      {cell.note && (
        <p className={cell.status === "missing" || cell.link_to_next === "broken" ? "text-red-800" : "text-amber-900"}>{cell.note}</p>
      )}
    </div>
  );
}

/** Problem → Gap → Research question → … → Conclusion, one row per line of argument, broken links in red. */
export function GoldenThreadMatrix({
  data,
  title,
  intro,
  unverifiedLabel,
}: {
  data: GoldenThread;
  title: string;
  intro: string;
  unverifiedLabel: string;
}) {
  const [open, setOpen] = useState<{ row: number; cell: number } | null>(null);
  const problems = data.missing + data.broken > 0;
  return (
    <section className="card space-y-3">
      <div>
        <h2 className="text-lg font-semibold">{title}</h2>
        <p className="text-sm text-stone-600">{intro}</p>
        <p className={`mt-1 text-sm font-medium ${problems ? "text-red-800" : "text-emerald-800"}`}>{data.summary}</p>
      </div>
      <ul className="flex flex-wrap gap-4 text-xs text-stone-600" aria-label="legend">
        <li className="flex items-center gap-1">
          <span className="inline-flex h-4 w-4 items-center justify-center rounded border border-emerald-600 bg-emerald-50 text-[10px]">
            ✓
          </span>
          {data.legend.legend_clear}
        </li>
        <li className="flex items-center gap-1">
          <span className="inline-flex h-4 w-4 items-center justify-center rounded border border-amber-500 bg-amber-50 text-[10px]">!</span>
          {data.legend.legend_weak}
        </li>
        <li className="flex items-center gap-1">
          <span className="inline-flex h-4 w-4 items-center justify-center rounded border-2 border-red-600 bg-red-50 text-[10px] text-red-700">
            ✕
          </span>
          {data.legend.legend_missing}
        </li>
      </ul>
      {data.rows.map((row, r) => (
        <div key={r}>
          <p className="mb-1 font-sans text-sm font-semibold">
            {row.label}
            {row.problems > 0 && <span className="ms-2 chip bg-red-100 text-red-800">{row.problems}</span>}
          </p>
          <div className="overflow-x-auto pb-1">
            <ol className="flex w-full min-w-[60rem] items-stretch">
              {row.cells.map((c, i) => {
                const st = CELL[c.status] ?? CELL.not_assessed;
                const selected = open?.row === r && open.cell === i;
                return (
                  <li key={c.stage} className="flex min-w-0 flex-1 basis-0 items-stretch">
                    <button
                      type="button"
                      onClick={() => setOpen(selected ? null : { row: r, cell: i })}
                      aria-expanded={selected}
                      className={`flex min-w-0 flex-1 flex-col rounded border p-2 text-start text-xs break-words hyphens-auto transition hover:shadow focus:outline-none focus-visible:ring-2 focus-visible:ring-accent ${st.box} ${selected ? "ring-2 ring-accent" : ""}`}
                    >
                      <span className="text-[11px] font-semibold uppercase opacity-80">{c.stage_label}</span>
                      <span className="mt-1 flex items-center gap-1 font-medium">
                        <span aria-hidden>{st.icon}</span>
                        {c.status_label}
                      </span>
                      {c.summary && <span className="mt-1 line-clamp-3 text-[11px] leading-snug opacity-90">{c.summary}</span>}
                    </button>
                    <Link cell={c} />
                  </li>
                );
              })}
            </ol>
          </div>
          {open?.row === r && row.cells[open.cell] && <Detail cell={row.cells[open.cell]} unverifiedLabel={unverifiedLabel} />}
        </div>
      ))}
    </section>
  );
}
