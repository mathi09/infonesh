"use client";

import { useState, type FormEvent } from "react";
import { api, errorText, formatDate } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { IndexingListView, IndexingListsView } from "@/lib/types";
import { Loading, useAdminData } from "./shared";

export function Lists() {
  const { t, locale } = useI18n();
  const { data, error, reload } = useAdminData<IndexingListsView>("/api/admin/indexing-lists");
  const [type, setType] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [fileDate, setFileDate] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: "ok" | "error"; text: string } | null>(null);

  async function upload(e: FormEvent) {
    e.preventDefault();
    if (!file || !type) return;
    setBusy(true);
    setMsg(null);
    const form = new FormData();
    form.append("list_type", type);
    form.append("file", file);
    if (fileDate) form.append("file_date", fileDate);
    if (note) form.append("note", note);
    try {
      const lst = await api.upload<IndexingListView>("/api/admin/indexing-lists", form);
      setMsg({ kind: "ok", text: t("admin.list_loaded", { n: lst.row_count }) });
      reload();
    } catch (err) {
      setMsg({ kind: "error", text: errorText(err, locale) });
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    try {
      await api.del(`/api/admin/indexing-lists/${id}`);
      reload();
    } catch (err) {
      setMsg({ kind: "error", text: errorText(err, locale) });
    }
  }

  if (!data) return <Loading error={error} />;
  const label = (lt: string) => data.types.find((x) => x.list_type === lt)?.label ?? lt;
  const chosen = data.types.find((x) => x.list_type === type);
  return (
    <div className="space-y-4">
      <form className="card space-y-3" onSubmit={upload}>
        <h2 className="text-lg font-semibold">{t("admin.upload_list")}</h2>
        <p className="text-sm text-stone-600">{t("admin.lists_intro")}</p>
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1 text-sm">
            <span className="font-medium">{t("admin.list_type")}</span>
            <select className="input w-full" value={type} required onChange={(e) => setType(e.target.value)}>
              <option value="">…</option>
              {data.types.map((x) => (
                <option key={x.list_type} value={x.list_type}>
                  {x.label ?? x.list_type}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-1 text-sm">
            <span className="font-medium">{t("admin.list_file")}</span>
            <input
              className="input w-full"
              type="file"
              accept=".csv,.tsv,.txt,.xlsx"
              required
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </label>
          <label className="space-y-1 text-sm">
            <span className="font-medium">{t("admin.list_date")}</span>
            <input className="input w-full" type="date" value={fileDate} onChange={(e) => setFileDate(e.target.value)} />
          </label>
          <label className="space-y-1 text-sm">
            <span className="font-medium">{t("admin.list_note")}</span>
            <input className="input w-full" value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
        </div>
        {chosen?.where && <p className="text-xs text-stone-500">{t("admin.list_where", { where: chosen.where })}</p>}
        {msg && (
          <p
            role={msg.kind === "error" ? "alert" : "status"}
            className={`text-sm ${msg.kind === "error" ? "text-red-700" : "text-emerald-800"}`}
          >
            {msg.text}
          </p>
        )}
        <button type="submit" className="btn" disabled={busy || !file || !type}>
          {t("admin.upload")}
        </button>
      </form>
      <div className="card overflow-x-auto p-0">
        <table className="w-full text-sm">
          <thead className="bg-stone-50 text-left text-xs uppercase text-stone-500">
            <tr>
              <th className="px-3 py-2">{t("admin.list_type")}</th>
              <th className="px-3 py-2">{t("admin.list_file")}</th>
              <th className="px-3 py-2 text-right">{t("admin.col.rows")}</th>
              <th className="px-3 py-2">{t("admin.col.loaded")}</th>
              <th className="px-3 py-2">{t("admin.col.status")}</th>
              <th className="px-3 py-2" />
            </tr>
          </thead>
          <tbody>
            {data.lists.length === 0 && (
              <tr>
                <td colSpan={6} className="px-3 py-4 text-center text-stone-500">
                  {t("admin.no_lists")}
                </td>
              </tr>
            )}
            {data.lists.map((l) => (
              <tr key={l.id} className={`border-t border-stone-100 ${l.active ? "" : "text-stone-400"}`}>
                <td className="px-3 py-2">{label(l.list_type)}</td>
                <td className="px-3 py-2">
                  {l.file_name}
                  {l.file_date && <div className="text-xs">{t("admin.file_dated", { date: formatDate(l.file_date, locale) })}</div>}
                  {l.source_note && <div className="text-xs">{l.source_note}</div>}
                </td>
                <td className="px-3 py-2 text-right tabular-nums">{l.row_count.toLocaleString()}</td>
                <td className="px-3 py-2">{formatDate(l.loaded_at, locale)}</td>
                <td className="px-3 py-2">{l.active ? t("admin.in_use") : t("admin.not_in_use")}</td>
                <td className="px-3 py-2">
                  {l.active && (
                    <button type="button" className="btn-quiet text-xs" onClick={() => remove(l.id)}>
                      {t("admin.stop_using")}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
