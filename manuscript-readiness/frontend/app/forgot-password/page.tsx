"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthCard, FormMessage, TextField } from "@/components/AuthCard";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";

export default function Page() {
  const { t, locale } = useI18n();
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/api/auth/forgot-password", { email });
      setSent(true);
    } catch (err) {
      setError(errorText(err, locale));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthCard
      title={t("auth.forgot_title")}
      footer={
        <Link href="/login" className="text-accent underline">
          {t("auth.back_to_sign_in")}
        </Link>
      }
    >
      {sent ? (
        <FormMessage kind="ok">{t("auth.reset_sent")}</FormMessage>
      ) : (
        <form className="space-y-3" onSubmit={submit}>
          <p className="text-sm text-stone-700">{t("auth.forgot_text")}</p>
          <TextField label={t("auth.email")} type="email" value={email} onChange={setEmail} autoComplete="email" />
          {error && <FormMessage kind="error">{error}</FormMessage>}
          <button type="submit" className="btn w-full" disabled={busy}>
            {t("auth.send_link")}
          </button>
        </form>
      )}
    </AuthCard>
  );
}
