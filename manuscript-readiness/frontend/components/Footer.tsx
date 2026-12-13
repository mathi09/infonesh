"use client";

import { useMeta } from "@/components/Providers";
import { useI18n } from "@/lib/i18n";

/** Integrity rule 3: the similarity notice is visible on every page. A draft translation says so. */
export function Footer() {
  const meta = useMeta();
  const { t, draft } = useI18n();
  if (!meta && !draft) return null;
  return (
    <footer className="mx-auto max-w-6xl space-y-1 px-4 pb-8 text-xs text-stone-500">
      {meta && <p>{meta.notices.similarity}</p>}
      {draft && <p>{t("common.translation_draft")}</p>}
    </footer>
  );
}
