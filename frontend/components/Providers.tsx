"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "@/lib/api";
import { AuthProvider } from "@/lib/auth";
import { I18nProvider, useI18n } from "@/lib/i18n";
import type { Meta } from "@/lib/types";

const MetaCtx = createContext<Meta | null>(null);
const MetaReloadCtx = createContext<() => void>(() => {});

function MetaProvider({ children }: { children: ReactNode }) {
  const { locale } = useI18n();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [reloads, setReloads] = useState(0);
  const reload = useCallback(() => setReloads((n) => n + 1), []);
  useEffect(() => {
    api
      .get<Meta>(`/api/meta?lang=${locale}`)
      .then(setMeta)
      .catch(() => setMeta(null));
  }, [locale, reloads]);
  return (
    <MetaReloadCtx.Provider value={reload}>
      <MetaCtx.Provider value={meta}>{children}</MetaCtx.Provider>
    </MetaReloadCtx.Provider>
  );
}

/** Fetch the backend metadata again, for example after an admin changes the system name. */
export function useMetaReload(): () => void {
  return useContext(MetaReloadCtx);
}

/** Backend metadata (article types, limits, notices) in the current UI language. */
export function useMeta(): Meta | null {
  return useContext(MetaCtx);
}

export function Providers({ children }: { children: ReactNode }) {
  return (
    <I18nProvider>
      <AuthProvider>
        <MetaProvider>{children}</MetaProvider>
      </AuthProvider>
    </I18nProvider>
  );
}
