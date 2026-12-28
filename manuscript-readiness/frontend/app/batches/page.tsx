"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { languageName } from "@/lib/languages";
import type { BatchListItem } from "@/lib/types";

/** A supervisor's batches: several manuscripts reviewed against the same journals. */
export default function BatchesPage() {
  const { t, locale } = useI18n();
  const [batches, setBatches] = useState<BatchListItem[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<BatchListItem[]>("/api/batches")
      .then(setBatches)
      .catch((e) => setError(errorText(e, locale)));
  }, [locale]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">{t("batch.list_title")}</h1>
        <Link className="btn ms-auto" href="/batches/new">
          {t("batch.new")}
        </Link>
      </div>
      <p className="text-sm text-stone-600">{t("batch.intro")}</p>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}
      {!batches && !error && <p className="text-stone-500">{t("common.loading")}</p>}
      {batches && batches.length === 0 && <p className="card text-sm text-stone-600">{t("batch.none")}</p>}
      {batches && batches.length > 0 && (
        <ul className="space-y-3">
          {batches.map((b) => (
            <li key={b.id} className="card flex flex-wrap items-center gap-3">
              <div className="min-w-0 flex-1">
                <Link className="font-semibold text-accent underline" href={`/batches/${b.id}`}>
                  {b.name ?? t("batch.untitled")}
                </Link>
                <p className="text-sm text-stone-600">
                  {formatDate(b.created_at, locale)} · {t("batch.count", { n: b.total })} · {languageName(b.report_language)}
                </p>
                {b.journals.length > 0 && <p className="truncate text-sm text-stone-600">{b.journals.join("; ")}</p>}
              </div>
              <span className={`chip ${b.finished === b.total ? "bg-emerald-100 text-emerald-800" : "bg-sky-100 text-sky-800"}`}>
                {t("batch.finished_of", { done: b.finished, total: b.total })}
              </span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
