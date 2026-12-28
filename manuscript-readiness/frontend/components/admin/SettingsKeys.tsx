"use client";

import { useState } from "react";
import { useMetaReload } from "@/components/Providers";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AdminSetting } from "@/lib/types";
import { Loading, useAdminData } from "./shared";

const GROUPS: AdminSetting["group"][] = ["general", "services", "ai", "limits"];

function SettingRow({ s, onSaved }: { s: AdminSetting; onSaved: (rows: AdminSetting[]) => void }) {
  const { t, locale } = useI18n();
  const [value, setValue] = useState(s.kind === "secret" ? "" : s.value == null ? "" : String(s.value));
  const [err, setErr] = useState<string | null>(null);
  const label = t(`admin.setting.${s.key}`);
  const reloadMeta = useMetaReload();

  async function send(v: string | null) {
    setErr(null);
    try {
      const r = await api.put<{ settings: AdminSetting[] }>("/api/admin/settings", { changes: { [s.key]: v } });
      onSaved(r.settings);
      reloadMeta();
    } catch (e) {
      setErr(errorText(e, locale));
    }
  }

  const input =
    s.kind === "choice" ? (
      <select className="input w-full" value={value} aria-label={label} onChange={(e) => setValue(e.target.value)}>
        {s.choices.map((c) => (
          <option key={c || "default"} value={c}>
            {c || t("admin.model_default")}
          </option>
        ))}
      </select>
    ) : (
      <input
        className="input w-full"
        type={s.kind === "secret" ? "password" : s.kind === "email" ? "email" : "text"}
        inputMode={s.kind === "int" || s.kind === "float" ? "decimal" : undefined}
        autoComplete={s.kind === "secret" ? "new-password" : "off"}
        value={value}
        aria-label={label}
        placeholder={s.kind === "secret" ? (s.is_set ? t("admin.secret_set") : t("admin.secret_unset")) : ""}
        onChange={(e) => setValue(e.target.value)}
      />
    );

  return (
    <div className="grid gap-2 border-t border-stone-100 py-3 md:grid-cols-[16rem_1fr_auto] md:items-start">
      <div>
        <div className="text-sm font-medium">{label}</div>
        <div className="mt-0.5 flex flex-wrap gap-1 text-xs">
          <span className={`chip ${s.source === "admin" ? "bg-accent-soft text-accent" : "bg-stone-100 text-stone-600"}`}>
            {t(`admin.source.${s.source}`)}
          </span>
          {s.updated_at && <span className="text-stone-500">{formatDate(s.updated_at, locale)}</span>}
        </div>
      </div>
      <div className="space-y-1">
        {input}
        <p className="text-xs text-stone-500">{t(`admin.setting_help.${s.key}`)}</p>
        {err && (
          <p role="alert" className="text-xs text-red-700">
            {err}
          </p>
        )}
      </div>
      <div className="flex gap-2">
        <button type="button" className="btn text-sm" disabled={s.kind === "secret" && value === ""} onClick={() => send(value)}>
          {t("common.save")}
        </button>
        {s.source === "admin" && (
          <button type="button" className="btn-quiet text-sm" onClick={() => send(null)}>
            {t("admin.use_env")}
          </button>
        )}
      </div>
    </div>
  );
}

export function SettingsKeys() {
  const { t } = useI18n();
  const { data, error, setData } = useAdminData<AdminSetting[]>("/api/admin/settings");
  if (!data) return <Loading error={error} />;
  return (
    <div className="space-y-4">
      <p className="text-sm text-stone-600">{t("admin.settings_intro")}</p>
      {GROUPS.map((g) => (
        <section key={g} className="card">
          <h2 className="text-lg font-semibold">{t(`admin.group.${g}`)}</h2>
          {data
            .filter((s) => s.group === g)
            .map((s) => (
              <SettingRow key={`${s.key}-${s.source}-${s.updated_at ?? ""}-${String(s.value ?? "")}`} s={s} onSaved={setData} />
            ))}
        </section>
      ))}
    </div>
  );
}
