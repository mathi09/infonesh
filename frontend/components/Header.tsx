"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LOCALES, useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";

const NAV = [
  { href: "/", key: "nav.dashboard" },
  { href: "/review/new", key: "nav.new_review" },
  { href: "/profiles", key: "nav.profiles" },
  { href: "/compare", key: "nav.compare" },
  { href: "/admin", key: "nav.admin" },
  { href: "/settings", key: "nav.settings" },
];

export function Header() {
  const { t, locale, setLocale } = useI18n();
  const meta = useMeta();
  const path = usePathname();
  return (
    <header className="border-b border-stone-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/" className="font-serif text-lg font-semibold text-accent">
          {meta?.app_name ?? "Manuscript Readiness Checker"}
        </Link>
        <nav className="flex flex-wrap gap-1 text-sm">
          {NAV.map((n) => {
            const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
            return (
              <Link
                key={n.href}
                href={n.href}
                className={`rounded px-2 py-1 ${active ? "bg-accent-soft text-accent" : "text-stone-600 hover:text-ink"}`}
              >
                {t(n.key)}
              </Link>
            );
          })}
        </nav>
        <label className="ml-auto flex items-center gap-2 text-sm text-stone-600">
          {t("nav.language")}
          <select className="rounded border border-stone-300 px-2 py-1" value={locale} onChange={(e) => setLocale(e.target.value)}>
            {LOCALES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <div className="bg-amber-50 px-4 py-1.5 text-center text-xs text-amber-900">{t("nav.phase_banner")}</div>
    </header>
  );
}
