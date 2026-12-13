"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { api, ApiError } from "@/lib/api";
import type { Account } from "@/lib/types";

/** Pages anyone can open without signing in. */
export const PUBLIC_PATHS = ["/login", "/register", "/verify", "/forgot-password", "/reset-password"];

interface AuthState {
  user: Account | null;
  loading: boolean;
  refresh: () => Promise<Account | null>;
  signOut: () => Promise<void>;
}

const Ctx = createContext<AuthState | null>(null);

/** The signed-in account (from the session cookie; the browser never sees the session value itself). */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Account | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    try {
      const me = await api.get<Account>("/api/auth/me");
      setUser(me);
      return me;
    } catch (e) {
      if (!(e instanceof ApiError) || e.status === 401) setUser(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  const signOut = useCallback(async () => {
    await api.post("/api/auth/logout", {}).catch(() => undefined);
    setUser(null);
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const value = useMemo(() => ({ user, loading, refresh, signOut }), [user, loading, refresh, signOut]);
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function isPublicPath(path: string): boolean {
  return PUBLIC_PATHS.some((p) => path === p || path.startsWith(`${p}/`));
}

/** Sends visitors without a session to the sign-in page. The API refuses them anyway; this only keeps the
 * interface from showing empty pages. */
export function AuthGate({ children }: { children: ReactNode }) {
  const { user, loading } = useAuth();
  const path = usePathname();
  const router = useRouter();
  const open = isPublicPath(path);

  useEffect(() => {
    if (!loading && !user && !open) router.replace(`/login?next=${encodeURIComponent(path)}`);
  }, [loading, user, open, path, router]);

  if (open) return <>{children}</>;
  if (loading || !user) return <p className="text-sm text-stone-500">…</p>;
  return <>{children}</>;
}

/** Shown on pages only a Master Admin may open. */
export function useIsAdmin(): boolean {
  return useAuth().user?.role === "master_admin";
}
