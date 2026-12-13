"use client";

import { useState } from "react";
import { useI18n } from "@/lib/i18n";
import { TableView, VIZ } from "./viz";

/** Reference types as ranked horizontal bars (largest first, "Other" last), one hue, share printed at the tip. */
export function TypeBars({ types }: { types: Record<string, { count: number; pct: number | null }> }) {
  const { t } = useI18n();
  const [active, setActive] = useState<string | null>(null);
  const rows = Object.entries(types).sort(([ka, a], [kb, b]) => {
    if ((ka === "other") !== (kb === "other")) return ka === "other" ? 1 : -1;
    return b.count - a.count;
  });
  const max = Math.max(1, ...rows.map(([, v]) => v.count));
  const countLabel = (n: number) => t(n === 1 ? "refs.count_one" : "refs.count_other", { n });
  return (
    <div>
      <ul className="space-y-1.5" onPointerLeave={() => setActive(null)}>
        {rows.map(([k, v]) => (
          <li
            key={k}
            tabIndex={0}
            onPointerEnter={() => setActive(k)}
            onFocus={() => setActive(k)}
            onBlur={() => setActive(null)}
            aria-label={`${t(`ref_types.${k}`)}: ${countLabel(v.count)}, ${v.pct ?? 0}%`}
            className="relative grid grid-cols-[minmax(6.5rem,9.5rem)_1fr_3rem] items-center gap-3 rounded py-0.5 outline-none focus-visible:ring-2 focus-visible:ring-accent/40"
          >
            <span className="text-sm text-stone-700">{t(`ref_types.${k}`)}</span>
            <span className="h-3.5">
              {v.count > 0 && (
                <span
                  className="block h-full"
                  style={{
                    width: `${(v.count / max) * 100}%`,
                    minWidth: 2,
                    background: active === k ? VIZ.seriesHover : VIZ.series,
                    borderStartEndRadius: 4,
                    borderEndEndRadius: 4,
                  }}
                />
              )}
            </span>
            <span className="text-end text-sm tabular-nums" style={{ color: VIZ.ink }}>
              {v.pct ?? 0}%
            </span>
            {active === k && (
              <span
                className="pointer-events-none absolute end-14 -top-1 z-10 -translate-y-full whitespace-nowrap rounded-md border border-stone-200 bg-white px-2 py-1 text-xs shadow-sm"
                role="presentation"
              >
                <span className="block font-semibold" style={{ color: VIZ.ink }}>
                  {countLabel(v.count)}
                </span>
                <span className="block" style={{ color: VIZ.ink2 }}>
                  {t(`ref_types.${k}`)}
                </span>
              </span>
            )}
          </li>
        ))}
      </ul>
      <TableView
        summary={t("refs.show_table")}
        head={[t("refs.col_type"), t("refs.col_count"), t("refs.col_share")]}
        rows={rows.map(([k, v]) => [t(`ref_types.${k}`), v.count, `${v.pct ?? 0}%`])}
      />
    </div>
  );
}
