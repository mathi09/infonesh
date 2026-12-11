"use client";

import { useMemo, useState } from "react";
import { useI18n } from "@/lib/i18n";
import { niceTicks, TableView, Tooltip, useElementWidth, VIZ } from "./viz";

const MAX_YEARS = 40; // older years are grouped into one "Before" column
const M = { left: 30, right: 8, top: 56, bottom: 24 };
const PLOT_H = 150;

interface Bin {
  key: string;
  tick: string;
  label: string;
  count: number;
  from: number;
  to: number;
}

interface Window {
  years: number;
  from_year: number;
  to_year: number;
  pct: number | null;
}

/** References per publication year, with brackets marking the recent-years windows (5 and 10 by default). */
export function YearChart({
  histogram,
  currentYear,
  windows,
}: {
  histogram: Record<string, number>;
  currentYear: number;
  windows: Window[];
}) {
  const { t } = useI18n();
  const { ref, width } = useElementWidth<HTMLDivElement>();
  const [active, setActive] = useState<number | null>(null);
  const countLabel = (n: number) => t(n === 1 ? "refs.count_one" : "refs.count_other", { n });

  const bins = useMemo<Bin[]>(() => {
    const years = Object.keys(histogram).map(Number);
    if (years.length === 0) return [];
    const last = Math.max(currentYear, ...years);
    const first = Math.min(...years);
    const start = last - first + 1 > MAX_YEARS ? last - MAX_YEARS + 1 : first;
    const out: Bin[] = [];
    if (start > first) {
      const earlier = years.filter((y) => y < start).reduce((s, y) => s + histogram[String(y)], 0);
      const label = t("refs.before_year", { year: start });
      out.push({ key: "earlier", tick: `<${start}`, label, count: earlier, from: first, to: start - 1 });
    }
    for (let y = start; y <= last; y++) {
      out.push({ key: String(y), tick: String(y), label: String(y), count: histogram[String(y)] ?? 0, from: y, to: y });
    }
    return out;
  }, [histogram, currentYear, t]);

  if (bins.length === 0) return <p className="text-sm text-stone-600">{t("refs.no_years")}</p>;

  const plotW = width - M.left - M.right;
  const band = plotW / bins.length;
  const barW = Math.max(1, Math.min(24, band - 2)); // 2px surface gap between neighbours
  const ticks = niceTicks(Math.max(...bins.map((b) => b.count)));
  const yMax = ticks[ticks.length - 1];
  const y = (v: number) => M.top + PLOT_H - (v / yMax) * PLOT_H;
  const xBand = (i: number) => M.left + i * band;
  const tickStep = [1, 2, 5, 10, 20].find((s) => (bins.length / s) * 36 <= plotW) ?? 20;
  const maxIndex = bins.reduce((best, b, i) => (b.count > bins[best].count ? i : best), 0);
  const indexOfYear = (year: number) => {
    const i = bins.findIndex((b) => b.from <= year && year <= b.to);
    return i === -1 ? (year < bins[0].from ? 0 : bins.length - 1) : i;
  };

  const bar = (i: number, b: Bin) => {
    if (b.count === 0) return null;
    const x = xBand(i) + (band - barW) / 2;
    const top = y(b.count);
    const base = M.top + PLOT_H;
    const r = Math.min(4, barW / 2, base - top); // rounded data end, square at the baseline
    const d = `M${x},${base}V${top + r}Q${x},${top} ${x + r},${top}H${x + barW - r}Q${x + barW},${top} ${x + barW},${top + r}V${base}Z`;
    return <path key={b.key} d={d} fill={active === i ? VIZ.seriesHover : VIZ.series} />;
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
      e.preventDefault();
      const step = e.key === "ArrowRight" ? 1 : -1;
      setActive((a) => Math.min(bins.length - 1, Math.max(0, (a ?? (step > 0 ? -1 : bins.length)) + step)));
    } else if (e.key === "Escape") setActive(null);
  };

  const shown = active === null ? null : bins[active];
  return (
    <div>
      <div ref={ref} className="relative" onPointerLeave={() => setActive(null)}>
        <svg
          width={width}
          height={M.top + PLOT_H + M.bottom}
          role="group"
          aria-label={t("refs.years_title")}
          aria-describedby="year-chart-hint"
          tabIndex={0}
          onKeyDown={onKey}
          onFocus={() => setActive((a) => a ?? maxIndex)}
          onBlur={() => setActive(null)}
          className="block outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
        >
          {ticks.map((v) => (
            <g key={v}>
              <line
                x1={M.left}
                x2={width - M.right}
                y1={y(v)}
                y2={y(v)}
                stroke={v === 0 ? VIZ.axis : VIZ.grid}
                strokeWidth={1}
                shapeRendering="crispEdges"
              />
              <text x={M.left - 6} y={y(v)} dy="0.32em" textAnchor="end" fontSize={11} fill={VIZ.ink2} className="tabular-nums">
                {v}
              </text>
            </g>
          ))}
          {windows.map((w, row) => {
            const x1 = xBand(indexOfYear(w.from_year)) + 1;
            const x2 = xBand(indexOfYear(w.to_year)) + band - 1;
            const ly = 17 + row * 18;
            const pct = w.pct === null ? "" : `: ${w.pct}%`;
            return (
              <g key={w.years} fill="none" stroke={VIZ.ink2} strokeWidth={1}>
                <path d={`M${x1},${ly + 4}V${ly}H${x2}V${ly + 4}`} shapeRendering="crispEdges" />
                <text x={x2} y={ly - 4} textAnchor="end" fontSize={11} fill={VIZ.ink2} stroke="none">
                  {t("refs.last_n_years", { n: w.years })}
                  {pct}
                </text>
              </g>
            );
          })}
          {bins.map((b, i) => bar(i, b))}
          {bins[maxIndex].count > 0 && (
            <text
              x={xBand(maxIndex) + band / 2}
              y={y(bins[maxIndex].count) - 4}
              textAnchor="middle"
              fontSize={11}
              fill={VIZ.ink}
              className="tabular-nums"
            >
              {bins[maxIndex].count}
            </text>
          )}
          {bins.map((b, i) =>
            b.key === "earlier" || (b.from % tickStep === 0 && !(bins[0].key === "earlier" && i * band < 44)) ? (
              <text
                key={b.key}
                x={xBand(i) + band / 2}
                y={M.top + PLOT_H + 16}
                textAnchor="middle"
                fontSize={11}
                fill={VIZ.ink2}
                className="tabular-nums"
              >
                {b.tick}
              </text>
            ) : null,
          )}
          {bins.map((b, i) => (
            <rect
              key={b.key}
              x={xBand(i)}
              y={M.top}
              width={band}
              height={PLOT_H}
              fill="transparent"
              onPointerEnter={() => setActive(i)}
            />
          ))}
        </svg>
        {shown && active !== null && (
          <Tooltip
            value={countLabel(shown.count)}
            label={shown.label}
            x={xBand(active) + band / 2}
            y={Math.min(y(shown.count), M.top + PLOT_H) - 6}
          />
        )}
        <p id="year-chart-hint" className="sr-only">
          {t("refs.keyboard_hint")}
        </p>
        <p className="sr-only" aria-live="polite">
          {shown ? `${shown.label}: ${countLabel(shown.count)}` : ""}
        </p>
      </div>
      <TableView
        summary={t("refs.show_table")}
        head={[t("refs.col_year"), t("refs.col_count")]}
        rows={bins.filter((b) => b.count > 0).map((b) => [b.label, b.count])}
      />
    </div>
  );
}
