"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";
import { AuthCard, FormMessage, TextField } from "@/components/AuthCard";
import { useMeta } from "@/components/Providers";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

function Reset() {
  const { t, locale } = useI18n();
  const meta = useMeta();
  const token = useSearchParams().get("token") ?? "";
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password !== repeat) {
      setError(t("auth.passwords_differ"));
      return;
    }
    setBusy(true);
    try {
      await api.post("/api/auth/reset-password", { token, password });
      setDone(true);
    } catch (err) {
      setError(errorText(err, locale));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard
      title={t("auth.reset_title")}
      footer={
        <Link href="/login" className="text-accent underline">
          {t("auth.back_to_sign_in")}
        </Link>
      }
    >
      {!token ? (
        <FormMessage kind="error">{t("auth.token_missing")}</FormMessage>
      ) : done ? (
        <FormMessage kind="ok">{t("auth.reset_done")}</FormMessage>
      ) : (
        <form className="space-y-3" onSubmit={submit}>
          <TextField
            label={t("auth.new_password")}
            type="password"
            value={password}
            onChange={setPassword}
            autoComplete="new-password"
            hint={t("auth.password_hint", { n: meta?.password_min_length ?? 10 })}
          />
          <TextField label={t("auth.password_repeat")} type="password" value={repeat} onChange={setRepeat} autoComplete="new-password" />
          {error && <FormMessage kind="error">{error}</FormMessage>}
          <button type="submit" className="btn w-full" disabled={busy}>
            {t("auth.save_password")}
          </button>
        </form>
      )}
    </AuthCard>
  );
}

export default function Page() {
  return (
    <Suspense>
      <Reset />
    </Suspense>
  );
}
