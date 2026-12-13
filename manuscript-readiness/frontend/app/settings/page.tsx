"use client";

import { useEffect, useState, type FormEvent } from "react";
import { FormMessage, TextField } from "@/components/AuthCard";
import { usd } from "@/components/admin/shared";
import { useMeta } from "@/components/Providers";
import { api, errorText, formatDate } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { LOCALES, useI18n } from "@/lib/i18n";
import type { Account } from "@/lib/types";

function AccountForm({ user }: { user: Account }) {
  const { t, locale } = useI18n();
  const { refresh } = useAuth();
  const [name, setName] = useState(user.display_name ?? "");
  const [lang, setLang] = useState(user.locale);
  const [notices, setNotices] = useState(user.email_notifications);
  const [msg, setMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    try {
      await api.patch("/api/auth/me", { display_name: name, locale: lang, email_notifications: notices });
      await refresh();
      setMsg({ kind: "ok", text: t("account.saved") });
    } catch (err) {
      setMsg({ kind: "error", text: errorText(err, locale) });
    }
  }

  return (
    <form className="card space-y-3" onSubmit={save}>
      <h2 className="text-lg font-semibold">{t("account.details")}</h2>
      <dl className="grid grid-cols-[10rem_1fr] gap-x-4 gap-y-1 text-sm">
        <dt className="text-stone-500">{t("auth.email")}</dt>
        <dd>{user.email}</dd>
        <dt className="text-stone-500">{t("account.role")}</dt>
        <dd>{user.role === "master_admin" ? t("account.role_admin") : t("account.role_user")}</dd>
        <dt className="text-stone-500">{t("account.member_since")}</dt>
        <dd>{formatDate(user.created_at, locale)}</dd>
      </dl>
      <TextField label={t("auth.display_name")} value={name} onChange={setName} required={false} />
      <label className="block space-y-1 text-sm">
        <span className="font-medium text-stone-700">{t("account.email_language")}</span>
        <select className="input w-full max-w-xs" value={lang} onChange={(e) => setLang(e.target.value)}>
          {LOCALES.map((l) => (
            <option key={l.code} value={l.code}>
              {l.name}
            </option>
          ))}
        </select>
      </label>
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" className="mt-1" checked={notices} onChange={(e) => setNotices(e.target.checked)} />
        <span>{t("account.email_notices")}</span>
      </label>
      {msg && <FormMessage kind={msg.kind}>{msg.text}</FormMessage>}
      <button type="submit" className="btn">
        {t("common.save")}
      </button>
    </form>
  );
}

function PasswordForm() {
  const { t, locale } = useI18n();
  const meta = useMeta();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [msg, setMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  async function save(e: FormEvent) {
    e.preventDefault();
    setMsg(null);
    if (next !== repeat) {
      setMsg({ kind: "error", text: t("auth.passwords_differ") });
      return;
    }
    try {
      await api.post("/api/auth/change-password", { current_password: current, new_password: next });
      setCurrent("");
      setNext("");
      setRepeat("");
      setMsg({ kind: "ok", text: t("account.password_changed") });
    } catch (err) {
      setMsg({ kind: "error", text: errorText(err, locale) });
    }
  }

  return (
    <form className="card space-y-3" onSubmit={save}>
      <h2 className="text-lg font-semibold">{t("account.change_password")}</h2>
      <TextField
        label={t("account.current_password")}
        type="password"
        value={current}
        onChange={setCurrent}
        autoComplete="current-password"
      />
      <TextField
        label={t("auth.new_password")}
        type="password"
        value={next}
        onChange={setNext}
        autoComplete="new-password"
        hint={t("auth.password_hint", { n: meta?.password_min_length ?? 10 })}
      />
      <TextField label={t("auth.password_repeat")} type="password" value={repeat} onChange={setRepeat} autoComplete="new-password" />
      <p className="text-xs text-stone-500">{t("account.password_other_browsers")}</p>
      {msg && <FormMessage kind={msg.kind}>{msg.text}</FormMessage>}
      <button type="submit" className="btn">
        {t("account.change_password")}
      </button>
    </form>
  );
}

export default function Page() {
  const { t } = useI18n();
  const meta = useMeta();
  const { user, refresh } = useAuth();

  useEffect(() => {
    void refresh(); // fresh spending figure
  }, [refresh]);

  if (!user) return null;
  const limit = user.monthly_ai_limit_usd;
  const share = limit ? Math.min(100, Math.round((user.ai_spent_this_month_usd / limit) * 100)) : null;

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">{t("nav.settings")}</h1>
      <div className="grid gap-6 lg:grid-cols-2">
        <AccountForm key={user.id} user={user} />
        <div className="space-y-6">
          <section className="card space-y-2">
            <h2 className="text-lg font-semibold">{t("account.ai_use")}</h2>
            <p className="text-sm">
              {t("account.ai_spent", { amount: usd(user.ai_spent_this_month_usd) })}{" "}
              {limit != null ? t("account.ai_limit", { amount: usd(limit) }) : t("account.ai_no_limit")}
            </p>
            {share != null && (
              <div
                className="h-2 w-full overflow-hidden rounded bg-stone-200"
                role="meter"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={share}
                aria-label={t("account.ai_use")}
              >
                <div className={`h-full ${share >= 100 ? "bg-red-600" : "bg-accent"}`} style={{ width: `${share}%` }} />
              </div>
            )}
            <p className="text-xs text-stone-500">{t("account.ai_note")}</p>
          </section>
          <section className="card space-y-2">
            <h2 className="text-lg font-semibold">{t("account.privacy")}</h2>
            <p className="text-sm text-stone-700">{t("account.retention", { days: meta?.retention_days ?? 30 })}</p>
            <p className="text-sm text-stone-700">{t("account.admin_view")}</p>
          </section>
          <PasswordForm />
        </div>
      </div>
    </div>
  );
}
