import { LOCALES } from "@/lib/i18n";
import type { Meta } from "@/lib/types";

/** The name of a language code, in that language (from messages/locales.json). */
export function languageName(code: string): string {
  return LOCALES.find((l) => l.code === code)?.name ?? code;
}

/**
 * Languages a report can be written in. These come from the backend's message catalogues (English and Bahasa Melayu),
 * which can be fewer than the interface languages.
 */
export function reportLanguages(meta: Meta | null): { code: string; name: string }[] {
  return (meta?.locales ?? ["en", "ms"]).map((code) => ({ code, name: languageName(code) }));
}
