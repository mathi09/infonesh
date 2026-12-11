"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Chart colours. One series only, so one hue. The app accent (#0f5c6e) fails the chart chroma check (it reads as
 * grey), so data marks use the validated reference blue; chrome and text use neutral inks, never the data colour.
 */
export const VIZ = {
  series: "#257de0",
  seriesHover: "#519ced",
  grid: "#e7e7e7",
  axis: "#c2c2c2",
  ink: "#191919",
  ink2: "#666666",
};

/** Width of an element, kept up to date as the layout changes. */
export function useElementWidth<T extends HTMLElement>(fallback = 600) {
  const ref = useRef<T | null>(null);
  const [width, setWidth] = useState(fallback);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const update = () => setWidth(Math.max(240, Math.floor(el.getBoundingClientRect().width)));
    update();
    const observer = new ResizeObserver(update);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);
  return { ref, width };
}

/** A rounded axis maximum and its ticks: at most four steps of 1, 2, 5, 10... */
export function niceTicks(max: number): number[] {
  const m = Math.max(1, max);
  const steps = [1, 2, 5, 10, 20, 25, 50, 100, 200, 500];
  const step = steps.find((s) => Math.ceil(m / s) <= 4) ?? Math.ceil(m / 4);
  const top = Math.ceil(m / step) * step;
  const ticks: number[] = [];
  for (let v = 0; v <= top; v += step) ticks.push(v);
  return ticks;
}

/** Hover and focus readout: the value leads, the label follows. Text only, never HTML from data. */
export function Tooltip({ value, label, x, y }: { value: string; label: string; x: number; y: number }) {
  return (
    <div
      className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md border border-stone-200 bg-white px-2 py-1 text-xs shadow-sm"
      style={{ left: x, top: y }}
      role="presentation"
    >
      <div className="font-semibold" style={{ color: VIZ.ink }}>
        {value}
      </div>
      <div style={{ color: VIZ.ink2 }}>{label}</div>
    </div>
  );
}

/** "Show as table": the chart's data for readers who cannot or prefer not to use the chart. */
export function TableView({ summary, head, rows }: { summary: string; head: string[]; rows: (string | number)[][] }) {
  return (
    <details className="mt-2 text-xs">
      <summary className="cursor-pointer text-stone-600 hover:text-ink">{summary}</summary>
      <table className="mt-2 w-full max-w-sm tabular-nums">
        <thead>
          <tr className="border-b border-stone-200 text-left text-stone-600">
            {head.map((h) => (
              <th key={h} className="py-1 pr-3 font-medium">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={String(r[0])} className="border-b border-stone-100">
              {r.map((c, i) => (
                <td key={i} className={`py-1 pr-3 ${i > 0 ? "text-right" : ""}`}>
                  {c}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
