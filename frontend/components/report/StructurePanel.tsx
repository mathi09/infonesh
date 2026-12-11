"use client";

import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";
import type { Structure } from "@/lib/types";

export function StructurePanel({ structure }: { structure: Structure }) {
  const { t } = useI18n();
  const meta = useMeta();
  const label = (k: string) => meta?.section_kinds.find((o) => o.value === k)?.label ?? k;
  const counts = Object.entries(structure.word_counts).filter(([k, v]) => v > 0 && k !== "total_all");
  return (
    <section className="card text-sm">
      <h2 className="mb-3 text-lg font-semibold">{t("report.structure")}</h2>
      <ul className="flex flex-wrap gap-1">
        {structure.sections.map((s, i) => (
          <li key={i} className="chip bg-stone-100 text-stone-700" title={t("report.confidence", { c: s.confidence })}>
            {label(s.kind)}
          </li>
        ))}
      </ul>
      <h3 className="mt-4 mb-1 font-sans text-sm font-semibold text-stone-600">{t("report.word_counts")}</h3>
      <ul className="grid grid-cols-2 gap-x-4">
        {counts.map(([k, v]) => (
          <li key={k} className="flex justify-between">
            <span>{label(k) === k ? t(`wordparts.${k}`) : label(k)}</span>
            <span>{v.toLocaleString()}</span>
          </li>
        ))}
        <li className="col-span-2 flex justify-between border-t border-stone-200 pt-1 font-semibold">
          <span>{t("wordparts.total")}</span>
          <span>{(structure.word_counts.total_all ?? 0).toLocaleString()}</span>
        </li>
      </ul>
    </section>
  );
}
