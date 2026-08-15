"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "@/lib/cn";
import { navForRole, type NavItem } from "@/lib/nav";
import type { Role } from "@/lib/constants";

export function Sidebar({ role }: { role: Role }) {
  const pathname = usePathname();
  const items = navForRole(role);

  return (
    <aside className="hidden lg:flex w-64 shrink-0 flex-col border-r border-slate-200 bg-navy-950 text-slate-200">
      <Link href="/dashboard" className="flex items-center gap-2 px-5 py-5 font-serif-heading text-base font-semibold text-white">
        <span className="inline-flex h-8 w-8 items-center justify-center rounded-md bg-gold-500 text-navy-950 text-xs font-bold">
          MJ
        </span>
        Research Navigator
      </Link>
      <nav className="scrollbar-thin flex-1 overflow-y-auto px-3 pb-6">
        {items.map((item) => (
          <SidebarEntry key={item.href} item={item} pathname={pathname} />
        ))}
      </nav>
      <div className="border-t border-white/10 px-4 py-3 text-[10px] text-slate-500">
        Ts Dr Mathivannan Jaganathan &middot; Public Domain
      </div>
    </aside>
  );
}

function SidebarEntry({ item, pathname }: { item: NavItem; pathname: string }) {
  const isActive = pathname === item.href || pathname.startsWith(item.href + "/");
  const [open, setOpen] = useState(isActive);
  const Icon = item.icon;

  if (!item.children) {
    return (
      <Link
        href={item.href}
        className={cn(
          "flex items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors",
          isActive ? "bg-white/10 text-white font-medium" : "text-slate-300 hover:bg-white/5 hover:text-white"
        )}
      >
        <Icon className="h-4 w-4 shrink-0" />
        <span className="truncate">{item.label}</span>
      </Link>
    );
  }

  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className={cn(
          "flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-sm transition-colors",
          isActive ? "bg-white/10 text-white font-medium" : "text-slate-300 hover:bg-white/5 hover:text-white"
        )}
      >
        <Icon className="h-4 w-4 shrink-0" />
        <span className="flex-1 truncate text-left">{item.label}</span>
        <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", open && "rotate-180")} />
      </button>
      {open ? (
        <div className="ml-6 mt-0.5 space-y-0.5 border-l border-white/10 pl-3">
          {item.children.map((child) => {
            const childActive = pathname === child.href;
            return (
              <Link
                key={child.href}
                href={child.href}
                className={cn(
                  "block rounded-md px-2.5 py-1.5 text-xs transition-colors",
                  childActive ? "bg-white/10 text-white font-medium" : "text-slate-400 hover:bg-white/5 hover:text-white"
                )}
              >
                {child.label}
              </Link>
            );
          })}
        </div>
      ) : null}
    </div>
  );
}
