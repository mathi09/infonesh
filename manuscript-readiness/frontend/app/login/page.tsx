"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";
import { AuthCard, FormMessage, TextField } from "@/components/AuthCard";
import { api, ApiError, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { Account } from "@/lib/types";

/** Only paths inside this site are followed after sign-in. */
function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

function LoginForm() {
  const { t, locale, setLocale } = useI18n();
  const { user, refresh } = useAuth();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [unverified, setUnverified] = useState(false);
  const [resent, setResent] = useState(false);

  useEffect(() => {
    if (user) router.replace(next);
  }, [user, next, router]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    setUnverified(false);
    try {
      const me = await api.post<Account>("/api/auth/login", { email, password });
      if (me.locale && me.locale !== locale) setLocale(me.locale);
      await refresh();
      router.replace(next);
    } catch (err) {
      setError(errorText(err, locale));
      setUnverified(err instanceof ApiError && err.key === "auth.email_not_verified");
    } finally {
      setBusy(false);
    }
  }

  async function resend() {
    await api.post("/api/auth/resend-verification", { email }).catch(() => undefined);
    setResent(true);
  }

  return (
    <AuthCard
      title={t("auth.sign_in")}
      footer={
        <>
          <p>
            <Link href="/forgot-password" className="text-accent underline">
              {t("auth.forgot_link")}
            </Link>
          </p>
          <p>
            {t("auth.no_account")}{" "}
            <Link href="/register" className="text-accent underline">
              {t("auth.register")}
            </Link>
          </p>
        </>
      }
    >
      <form className="space-y-3" onSubmit={submit}>
        <TextField label={t("auth.email")} type="email" value={email} onChange={setEmail} autoComplete="username" />
        <TextField label={t("auth.password")} type="password" value={password} onChange={setPassword} autoComplete="current-password" />
        {error && <FormMessage kind="error">{error}</FormMessage>}
        {unverified &&
          (resent ? (
            <FormMessage kind="info">{t("auth.check_email")}</FormMessage>
          ) : (
            <button type="button" className="btn-quiet" onClick={resend}>
              {t("auth.resend")}
            </button>
          ))}
        <button type="submit" className="btn w-full" disabled={busy}>
          {busy ? t("auth.signing_in") : t("auth.sign_in")}
        </button>
      </form>
    </AuthCard>
  );
}

export default function Page() {
  return (
    <Suspense>
      <LoginForm />
    </Suspense>
  );
}
