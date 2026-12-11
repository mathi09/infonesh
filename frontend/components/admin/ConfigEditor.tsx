"use client";

import { useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ConfigFileInfo, ConfigFileView } from "@/lib/types";
import { Loading, useAdminData } from "./shared";

/** History ids carry a UTC stamp such as 20261211T093000Z; show it as a local date and time. */
function stampText(stamp: string, locale: string): string {
  const m = stamp.match(/^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})Z$/);
  if (!m) return stamp;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3], +m[4], +m[5], +m[6]));
  return d.toLocaleString(locale === "ms" ? "ms-MY" : "en-GB");
}

export function ConfigEditor() {
  const { t, locale } = useI18n();
  const { data: files, error } = useAdminData<ConfigFileInfo[]>("/api/admin/config");
  const [name, setName] = useState("scoring.yaml");
  const [view, setView] = useState<ConfigFileView | null>(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  const [msg, setMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setMsg(null);
    api
      .get<ConfigFileView>(`/api/admin/config/${encodeURIComponent(name)}`)
      .then((v) => {
        setView(v);
        setText(v.text);
      })
      .catch((e) => setMsg({ kind: "error", text: errorText(e, locale) }));
  }, [name, locale]);

  async function save() {
    setBusy(true);
    setMsg(null);
    try {
      const v = await api.put<ConfigFileView>(`/api/admin/config/${encodeURIComponent(name)}`, { text, note: note || null });
      setView(v);
      setText(v.text);
      setNote("");
      setMsg({ kind: "ok", text: t("admin.config_saved") });
    } catch (e) {
      setMsg({ kind: "error", text: errorText(e, locale) });
    } finally {
      setBusy(false);
    }
  }

  async function loadOld(id: string) {
    try {
      const old = await api.get<{ text: string }>(`/api/admin/config/${encodeURIComponent(name)}/history/${encodeURIComponent(id)}`);
      setText(old.text);
      setMsg({ kind: "ok", text: t("admin.config_old_loaded") });
    } catch (e) {
      setMsg({ kind: "error", text: errorText(e, locale) });
    }
  }

  if (!files) return <Loading error={error} />;
  const dirty = view != null && text !== view.text;
  const info = files.find((f) => f.name === name);
  return (
    <div className="space-y-3">
      <p className="text-sm text-stone-600">{t("admin.config_intro")}</p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1 text-sm">
          <span className="font-medium">{t("admin.config_file")}</span>
          <select className="input" value={name} onChange={(e) => setName(e.target.value)}>
            {files.map((f) => (
              <option key={f.name} value={f.name}>
                {f.name}
              </option>
            ))}
          </select>
        </label>
        {view && view.history.length > 0 && (
          <label className="space-y-1 text-sm">
            <span className="font-medium">{t("admin.config_history")}</span>
            <select className="input" value="" onChange={(e) => e.target.value && loadOld(e.target.value)}>
              <option value="">…</option>
              {view.history.map((h) => (
                <option key={h.id} value={h.id}>
                  {stampText(h.saved_at, locale)}
                </option>
              ))}
            </select>
          </label>
        )}
        {info && !info.writable && <span className="chip bg-amber-100 text-amber-900">{t("admin.config_read_only")}</span>}
      </div>
      <textarea
        className="input h-[28rem] w-full font-mono text-xs leading-5"
        spellCheck={false}
        aria-label={name}
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <div className="flex flex-wrap items-center gap-3">
        <input
          className="input w-full max-w-md"
          placeholder={t("admin.config_note")}
          aria-label={t("admin.config_note")}
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
        <button type="button" className="btn" disabled={!dirty || busy} onClick={save}>
          {t("admin.config_save")}
        </button>
        {dirty && view && (
          <button type="button" className="btn-quiet" onClick={() => setText(view.text)}>
            {t("admin.config_discard")}
          </button>
        )}
      </div>
      {msg && (
        <p
          role={msg.kind === "error" ? "alert" : "status"}
          className={`whitespace-pre-wrap text-sm ${msg.kind === "error" ? "text-red-700" : "text-emerald-800"}`}
        >
          {msg.text}
        </p>
      )}
    </div>
  );
}
