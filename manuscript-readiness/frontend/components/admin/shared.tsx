"use client";

import { useCallback, useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export function usd(n: number | null | undefined): string {
  if (n == null) return "";
  // Small amounts keep four decimals so a few cents of AI use is visible; zero reads as US$0.00.
  return `US$${n.toFixed(n > 0 && n < 1 ? 4 : 2)}`;
}

/** Load one admin endpoint, with reload and a bilingual error. */
export function useAdminData<T>(path: string) {
  const { locale } = useI18n();
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reload = useCallback(() => {
    api
      .get<T>(path)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((e) => setError(errorText(e, locale)));
  }, [path, locale]);
  useEffect(() => {
    reload();
  }, [reload]);
  return { data, error, reload, setData };
}

export function Loading({ error }: { error: string | null }) {
  const { t } = useI18n();
  return error ? (
    <p role="alert" className="text-sm text-red-700">
      {error}
    </p>
  ) : (
    <p className="text-sm text-stone-500">{t("common.loading")}</p>
  );
}

export function Stat({ label, value, note }: { label: string; value: string | number; note?: string }) {
  return (
    <div className="card">
      <div className="text-xs uppercase tracking-wide text-stone-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold tabular-nums">{value}</div>
      {note && <div className="mt-1 text-xs text-stone-500">{note}</div>}
    </div>
  );
}
