"use client";

import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { I18nProvider, useI18n } from "@/lib/i18n";
import type { Meta } from "@/lib/types";

const MetaCtx = createContext<Meta | null>(null);

function MetaProvider({ children }: { children: ReactNode }) {
  const { locale } = useI18n();
  const [meta, setMeta] = useState<Meta | null>(null);
  useEffect(() => {
    api
      .get<Meta>(`/api/meta?lang=${locale}`)
      .then(setMeta)
      .catch(() => setMeta(null));
  }, [locale]);
  return <MetaCtx.Provider value={meta}>{children}</MetaCtx.Provider>;
}

/** Backend metadata (article types, limits, notices) in the current UI language. */
export function useMeta(): Meta | null {
  return useContext(MetaCtx);
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <I18nProvider>
      <MetaProvider>{children}</MetaProvider>
    </I18nProvider>
  );
}
