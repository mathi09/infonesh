"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bell, Search, LogOut, Menu } from "lucide-react";
import { logoutAction } from "@/app/(auth)/actions";
import { navForRole } from "@/lib/nav";
import { ROLE_LABELS, type Role } from "@/lib/constants";
import { useState } from "react";
import { cn } from "@/lib/cn";

export function Topbar({
  fullName,
  role,
  unreadNotifications,
}: {
  fullName: string;
  role: Role;
  unreadNotifications: number;
}) {
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const navItems = navForRole(role);

  return (
    <header className="sticky top-0 z-30 flex flex-col border-b border-slate-200 bg-white">
      <div className="flex h-14 items-center gap-3 px-4 lg:px-6">
        <button
          type="button"
          className="lg:hidden rounded-md p-1.5 text-navy-900 hover:bg-slate-100"
          onClick={() => setMobileOpen((o) => !o)}
        >
          <Menu className="h-5 w-5" />
        </button>

        <form
          action="/search"
          className="hidden md:flex flex-1 max-w-md items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5"
        >
          <Search className="h-4 w-4 text-slate-400" />
          <input
            name="q"
            placeholder="Search researchers, projects, journals, grants…"
            className="flex-1 bg-transparent text-sm outline-none placeholder:text-slate-400"
          />
        </form>

        <div className="flex-1 md:hidden" />

        <div className="flex items-center gap-3">
          <Link href="/calendar" className="relative rounded-md p-2 text-navy-900 hover:bg-slate-100" aria-label="Notifications">
            <Bell className="h-5 w-5" />
            {unreadNotifications > 0 ? (
              <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-danger-600 px-1 text-[10px] font-semibold text-white">
                {unreadNotifications > 9 ? "9+" : unreadNotifications}
              </span>
            ) : null}
          </Link>
          <div className="hidden sm:flex items-center gap-2 border-l border-slate-200 pl-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-navy-900 text-xs font-semibold text-white">
              {fullName
                .split(" ")
                .map((p) => p[0])
                .slice(0, 2)
                .join("")}
            </div>
            <div className="leading-tight">
              <p className="text-xs font-medium text-navy-950">{fullName}</p>
              <p className="text-[10px] text-slate-500">{ROLE_LABELS[role]}</p>
            </div>
          </div>
          <form action={logoutAction}>
            <button type="submit" className="rounded-md p-2 text-slate-500 hover:bg-slate-100 hover:text-danger-600" aria-label="Sign out">
              <LogOut className="h-4 w-4" />
            </button>
          </form>
        </div>
      </div>

      {mobileOpen ? (
        <div className="lg:hidden border-t border-slate-200 bg-navy-950 px-3 py-3">
          <select
            className="w-full rounded-lg border border-white/20 bg-navy-900 px-3 py-2 text-sm text-white"
            onChange={(e) => {
              if (e.target.value) router.push(e.target.value);
              setMobileOpen(false);
            }}
            defaultValue=""
          >
            <option value="" disabled>
              Jump to…
            </option>
            {navItems.map((item) => (
              <option key={item.href} value={item.href}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
      ) : null}
    </header>
  );
}
