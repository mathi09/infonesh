"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LOCALES, useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";
import { useAuth } from "@/lib/auth";

const NAV = [
  { href: "/", key: "nav.dashboard" },
  { href: "/review/new", key: "nav.new_review" },
  { href: "/batches", key: "nav.batches" },
  { href: "/profiles", key: "nav.profiles" },
  { href: "/compare", key: "nav.compare" },
  { href: "/admin", key: "nav.admin", admin: true },
  { href: "/settings", key: "nav.settings" },
];

export function Header() {
  const { t, locale, setLocale } = useI18n();
  const meta = useMeta();
  const path = usePathname();
  const router = useRouter();
  const { user, signOut } = useAuth();
  const items = NAV.filter((n) => user && (!n.admin || user.role === "master_admin"));

  async function onSignOut() {
    await signOut();
    router.replace("/login");
  }

  return (
    <header className="border-b border-stone-200 bg-white">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/" className="font-serif text-lg font-semibold text-accent">
          {meta?.app_name ?? "Manuscript Readiness Checker"}
        </Link>
        <nav className="flex flex-wrap gap-1 text-sm" aria-label={t("nav.main")}>
          {items.map((n) => {
            const active = n.href === "/" ? path === "/" : path.startsWith(n.href);
            return (
              <Link
                key={n.href}
                href={n.href}
                aria-current={active ? "page" : undefined}
                className={`rounded px-2 py-1 ${active ? "bg-accent-soft text-accent" : "text-stone-600 hover:text-ink"}`}
              >
                {t(n.key)}
              </Link>
            );
          })}
        </nav>
        <div className="ms-auto flex flex-wrap items-center gap-3 text-sm text-stone-600">
          <label className="flex items-center gap-2">
            {t("nav.language")}
            <select className="rounded border border-stone-300 px-2 py-1" value={locale} onChange={(e) => setLocale(e.target.value)}>
              {LOCALES.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.name}
                </option>
              ))}
            </select>
          </label>
          {user ? (
            <span className="flex items-center gap-2">
              <span className="max-w-[16rem] truncate" title={user.email}>
                {user.display_name || user.email}
              </span>
              {user.role === "master_admin" && <span className="chip bg-accent-soft text-accent">{t("account.role_admin")}</span>}
              <button type="button" className="btn-quiet" onClick={onSignOut}>
                {t("auth.sign_out")}
              </button>
            </span>
          ) : (
            <Link href="/login" className="btn-quiet">
              {t("auth.sign_in")}
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}
