"use client";

import { useI18n } from "@/lib/i18n";

/** Pages planned for later phases say so plainly instead of pretending to work. */
export function NotAvailable({ titleKey, textKey }: { titleKey: string; textKey: string }) {
  const { t } = useI18n();
  return (
    <section className="card max-w-2xl space-y-2">
      <h1 className="text-2xl font-semibold">{t(titleKey)}</h1>
      <p className="chip bg-stone-100 text-stone-600">{t("common.not_available_yet")}</p>
      <p className="text-stone-700">{t(textKey)}</p>
    </section>
  );
}
