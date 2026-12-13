"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthCard, FormMessage, TextField } from "@/components/AuthCard";
import { useMeta } from "@/components/Providers";
import { api, errorText } from "@/lib/api";
import { LOCALES, useI18n } from "@/lib/i18n";

export default function Page() {
  const { t, locale } = useI18n();
  const meta = useMeta();
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [lang, setLang] = useState(locale);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<"check_email" | "registered" | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password !== repeat) {
      setError(t("auth.passwords_differ"));
      return;
    }
    setBusy(true);
    try {
      const r = await api.post<{ status: "check_email" | "registered" }>("/api/auth/register", {
        email,
        password,
        display_name: name || null,
        locale: lang,
      });
      setDone(r.status);
    } catch (err) {
      setError(errorText(err, locale));
    } finally {
      setBusy(false);
    }
  }

  const footer = (
    <p>
      {t("auth.have_account")}{" "}
      <Link href="/login" className="text-accent underline">
        {t("auth.sign_in")}
      </Link>
    </p>
  );

  if (done)
    return (
      <AuthCard title={t("auth.register")} footer={footer}>
        <FormMessage kind="ok">{done === "check_email" ? t("auth.register_check_email") : t("auth.registered")}</FormMessage>
      </AuthCard>
    );

  return (
    <AuthCard title={t("auth.register")} footer={footer}>
      <form className="space-y-3" onSubmit={submit}>
        <TextField label={t("auth.email")} type="email" value={email} onChange={setEmail} autoComplete="email" />
        <TextField label={t("auth.display_name")} value={name} onChange={setName} autoComplete="name" required={false} />
        <TextField
          label={t("auth.password")}
          type="password"
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
          hint={t("auth.password_hint", { n: meta?.password_min_length ?? 10 })}
        />
        <TextField label={t("auth.password_repeat")} type="password" value={repeat} onChange={setRepeat} autoComplete="new-password" />
        <label className="block space-y-1 text-sm">
          <span className="font-medium text-stone-700">{t("account.email_language")}</span>
          <select className="input w-full" value={lang} onChange={(e) => setLang(e.target.value)}>
            {LOCALES.map((l) => (
              <option key={l.code} value={l.code}>
                {l.name}
              </option>
            ))}
          </select>
        </label>
        <p className="text-xs text-stone-500">{t("auth.privacy_note")}</p>
        {error && <FormMessage kind="error">{error}</FormMessage>}
        <button type="submit" className="btn w-full" disabled={busy}>
          {t("auth.register")}
        </button>
      </form>
    </AuthCard>
  );
}
