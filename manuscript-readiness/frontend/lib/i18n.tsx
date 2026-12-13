"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import locales from "@/messages/locales.json";
import en from "@/messages/en.json";

type Messages = Record<string, unknown>;
export type Locale = string;
/**
 * Interface languages. "dir" is "rtl" for right-to-left scripts. "draft" marks a translation that a native speaker
 * has not checked yet; any key it lacks is shown in English (the Master Admin pages are English and Malay only).
 */
export const LOCALES: { code: string; name: string; dir?: string; draft?: boolean }[] = locales;
const STORAGE_KEY = "mr-locale";

function lookup(messages: Messages, key: string): string | undefined {
  let node: unknown = messages;
  for (const part of key.split(".")) {
    if (node && typeof node === "object" && part in (node as Messages)) node = (node as Messages)[part];
    else return undefined;
  }
  return typeof node === "string" ? node : undefined;
}

function format(template: string, params?: Record<string, string | number>): string {
  if (!params) return template;
  return template.replace(/\{(\w+)\}/g, (m, k) => (k in params ? String(params[k]) : m));
}

interface I18n {
  locale: Locale;
  /** True for a translation not yet checked by a native speaker. */
  draft: boolean;
  setLocale: (l: Locale) => void;
  t: (key: string, params?: Record<string, string | number>) => string;
}

const Ctx = createContext<I18n | null>(null);

/** UI messages live in /messages/<code>.json. Adding a language = adding a file and a line in locales.json. */
export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("en");
  const [messages, setMessages] = useState<Messages>(en);

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved && LOCALES.some((l) => l.code === saved)) setLocaleState(saved);
  }, []);

  useEffect(() => {
    let alive = true;
    import(`@/messages/${locale}.json`).then((m) => alive && setMessages(m.default as Messages)).catch(() => alive && setMessages(en));
    document.documentElement.lang = locale;
    document.documentElement.dir = LOCALES.find((l) => l.code === locale)?.dir === "rtl" ? "rtl" : "ltr";
    return () => {
      alive = false;
    };
  }, [locale]);

  const setLocale = useCallback((l: Locale) => {
    window.localStorage.setItem(STORAGE_KEY, l);
    setLocaleState(l);
  }, []);

  const t = useCallback(
    (key: string, params?: Record<string, string | number>) => format(lookup(messages, key) ?? lookup(en, key) ?? key, params),
    [messages],
  );

  const draft = Boolean(LOCALES.find((l) => l.code === locale)?.draft);
  const value = useMemo(() => ({ locale, draft, setLocale, t }), [locale, draft, setLocale, t]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useI18n(): I18n {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useI18n must be used inside I18nProvider");
  return ctx;
}
