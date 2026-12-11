"use client";

import { useState } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";
import type { AdminUser } from "@/lib/types";
import { Loading, useAdminData, usd } from "./shared";

function LimitEditor({ user, onSaved }: { user: AdminUser; onSaved: (u: AdminUser) => void }) {
  const { t, locale } = useI18n();
  const [value, setValue] = useState(user.monthly_ai_limit_usd == null ? "" : String(user.monthly_ai_limit_usd));
  const [err, setErr] = useState<string | null>(null);
  async function save() {
    setErr(null);
    const v = value.trim() === "" ? null : Number(value);
    if (v != null && (Number.isNaN(v) || v < 0)) {
      setErr(t("admin.limit_invalid"));
      return;
    }
    try {
      onSaved(await api.patch<AdminUser>(`/api/admin/users/${user.id}`, { monthly_ai_limit_usd: v }));
    } catch (e) {
      setErr(errorText(e, locale));
    }
  }
  return (
    <span className="flex items-center gap-1">
      <input
        className="input w-24 py-0.5"
        inputMode="decimal"
        value={value}
        placeholder={t("admin.no_limit")}
        aria-label={t("admin.col.limit")}
        onChange={(e) => setValue(e.target.value)}
      />
      <button type="button" className="btn-quiet text-xs" onClick={save}>
        {t("common.save")}
      </button>
      {err && <span className="text-xs text-red-700">{err}</span>}
    </span>
  );
}

export function Users() {
  const { t, locale } = useI18n();
  const { user: me } = useAuth();
  const [q, setQ] = useState("");
  const { data, error, setData } = useAdminData<AdminUser[]>(`/api/admin/users${q ? `?q=${encodeURIComponent(q)}` : ""}`);
  const [msg, setMsg] = useState<string | null>(null);

  function replace(u: AdminUser) {
    setData((rows) => (rows ?? []).map((r) => (r.id === u.id ? u : r)));
  }

  async function patch(u: AdminUser, body: Record<string, unknown>) {
    setMsg(null);
    try {
      replace(await api.patch<AdminUser>(`/api/admin/users/${u.id}`, body));
    } catch (e) {
      setMsg(errorText(e, locale));
    }
  }

  async function sendReset(u: AdminUser) {
    setMsg(null);
    try {
      await api.post(`/api/admin/users/${u.id}/send-reset`, {});
      setMsg(t("admin.reset_sent", { email: u.email }));
    } catch (e) {
      setMsg(errorText(e, locale));
    }
  }

  return (
    <div className="space-y-3">
      <input
        className="input w-full max-w-sm"
        type="search"
        placeholder={t("admin.search_users")}
        aria-label={t("admin.search_users")}
        value={q}
        onChange={(e) => setQ(e.target.value)}
      />
      {msg && (
        <p role="status" className="text-sm text-stone-700">
          {msg}
        </p>
      )}
      {!data ? (
        <Loading error={error} />
      ) : (
        <div className="card overflow-x-auto p-0">
          <table className="w-full text-sm">
            <thead className="bg-stone-50 text-left text-xs uppercase text-stone-500">
              <tr>
                <th className="px-3 py-2">{t("admin.col.user")}</th>
                <th className="px-3 py-2">{t("admin.col.role")}</th>
                <th className="px-3 py-2">{t("admin.col.status")}</th>
                <th className="px-3 py-2 text-right">{t("admin.col.runs")}</th>
                <th className="px-3 py-2 text-right">{t("admin.col.spent")}</th>
                <th className="px-3 py-2">{t("admin.col.limit")}</th>
                <th className="px-3 py-2">{t("admin.col.actions")}</th>
              </tr>
            </thead>
            <tbody>
              {data.map((u) => {
                const self = u.id === me?.id;
                return (
                  <tr key={u.id} className="border-t border-stone-100 align-top">
                    <td className="px-3 py-2">
                      <div className="font-medium">{u.email}</div>
                      <div className="text-xs text-stone-500">
                        {u.display_name ? `${u.display_name} · ` : ""}
                        {t("admin.last_login", { date: u.last_login_at ? formatDate(u.last_login_at, locale) : t("admin.never") })}
                      </div>
                    </td>
                    <td className="px-3 py-2">
                      <select
                        className="input min-w-[9.5rem] py-0.5"
                        value={u.role}
                        disabled={self}
                        aria-label={t("admin.col.role")}
                        onChange={(e) => patch(u, { role: e.target.value })}
                      >
                        <option value="user">{t("account.role_user")}</option>
                        <option value="master_admin">{t("account.role_admin")}</option>
                      </select>
                    </td>
                    <td className="space-y-1 px-3 py-2">
                      <div>{u.is_active ? t("admin.active") : <span className="text-red-700">{t("admin.disabled")}</span>}</div>
                      {!u.email_verified && (
                        <button type="button" className="btn-quiet text-xs" onClick={() => patch(u, { email_verified: true })}>
                          {t("admin.mark_verified")}
                        </button>
                      )}
                    </td>
                    <td className="px-3 py-2 text-right tabular-nums">{u.runs_this_month}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{usd(u.ai_spent_this_month_usd)}</td>
                    <td className="px-3 py-2">
                      <LimitEditor key={`${u.id}-${u.monthly_ai_limit_usd}`} user={u} onSaved={replace} />
                    </td>
                    <td className="space-x-2 whitespace-nowrap px-3 py-2">
                      {!self && (
                        <button type="button" className="btn-quiet text-xs" onClick={() => patch(u, { is_active: !u.is_active })}>
                          {u.is_active ? t("admin.disable") : t("admin.enable")}
                        </button>
                      )}
                      {u.is_active && (
                        <button type="button" className="btn-quiet text-xs" onClick={() => sendReset(u)}>
                          {t("admin.send_reset")}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-xs text-stone-500">{t("admin.limit_note")}</p>
    </div>
  );
}
