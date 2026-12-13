"use client";

import { useRouter } from "next/navigation";
import { useCallback, useRef, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";
import { JournalPicker } from "@/components/journal/JournalPicker";
import { languageName, reportLanguages } from "@/lib/languages";
import type { Batch, Manuscript } from "@/lib/types";

interface Row {
  key: string;
  filename: string;
  status: "waiting" | "uploading" | "ready" | "error";
  manuscript?: Manuscript;
  error?: string;
  label: string;
  articleType: string;
  authors: string;
}

function stem(filename: string): string {
  return filename.replace(/\.[^.]+$/, "").slice(0, 120);
}

/** Batch review for supervisors: several manuscripts, the same journals, one report language. */
export default function NewBatchPage() {
  const { t, locale } = useI18n();
  const meta = useMeta();
  const router = useRouter();
  const [name, setName] = useState("");
  const [rows, setRows] = useState<Row[]>([]);
  const [defaultType, setDefaultType] = useState("quantitative");
  const [chosen, setChosen] = useState<string[]>([]);
  const [names, setNames] = useState<Record<string, string>>({});
  const [connecting, setConnecting] = useState(false);
  const [reportLang, setReportLang] = useState("en");
  const [ack, setAck] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const queue = useRef<Promise<void>>(Promise.resolve());

  const max = meta?.max_batch_size ?? 10;
  const accept = (meta?.upload_extensions ?? [".docx", ".pdf"]).join(",");
  const onError = useCallback((message: string) => setError(message), []);
  const update = (key: string, patch: Partial<Row>) => setRows((rs) => rs.map((r) => (r.key === key ? { ...r, ...patch } : r)));

  function addFiles(list: FileList | null) {
    if (!list) return;
    setError(null);
    const room = max - rows.length;
    const files = Array.from(list);
    if (files.length > room) setError(t("batch.too_many_files", { max }));
    const added: Row[] = files.slice(0, Math.max(room, 0)).map((f, i) => ({
      key: `${Date.now()}-${i}-${f.name}`,
      filename: f.name,
      status: "waiting",
      label: stem(f.name),
      articleType: defaultType,
      authors: "",
    }));
    setRows((rs) => [...rs, ...added]);
    // Upload one file at a time, in the order chosen.
    added.forEach((row, i) => {
      const file = files[i];
      queue.current = queue.current.then(async () => {
        update(row.key, { status: "uploading" });
        const form = new FormData();
        form.append("file", file);
        try {
          const uploaded = await api.upload<Manuscript>("/api/manuscripts", form);
          const detail = await api.get<Manuscript>(`/api/manuscripts/${uploaded.id}`);
          update(row.key, { status: "ready", manuscript: detail });
        } catch (e) {
          update(row.key, { status: "error", error: errorText(e, locale) });
        }
      });
    });
  }

  async function remove(row: Row) {
    // The copy uploaded for this batch is deleted at once rather than left until the retention period ends.
    if (row.manuscript) {
      try {
        await api.del(`/api/manuscripts/${row.manuscript.id}`);
      } catch (e) {
        setError(errorText(e, locale));
        return;
      }
    }
    setRows((rs) => rs.filter((r) => r.key !== row.key));
  }

  const ready = rows.filter((r) => r.status === "ready" && r.manuscript);
  const pending = rows.some((r) => r.status === "waiting" || r.status === "uploading");

  async function start() {
    if (ready.length === 0) return setError(t("batch.need_files"));
    if (chosen.length === 0) return setError(t("review.need_journal"));
    if (chosen.length > (meta?.max_journals_per_run ?? 5)) return setError(t("review.too_many", { max: meta?.max_journals_per_run ?? 5 }));
    setBusy(true);
    setError(null);
    try {
      const batch = await api.post<Batch>("/api/batches", {
        name: name.trim() || null,
        profile_ids: chosen,
        report_language: reportLang,
        items: ready.map((r) => ({
          manuscript_id: r.manuscript!.id,
          article_type: r.articleType,
          label: r.label.trim() || null,
          author_names: r.authors
            .split("\n")
            .map((s) => s.trim())
            .filter(Boolean),
        })),
        notice_acknowledged: ack,
      });
      router.push(`/batches/${batch.id}`);
    } catch (e) {
      setError(errorText(e, locale));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-2xl font-semibold">{t("batch.new")}</h1>
      <p className="text-sm text-stone-600">{t("batch.intro")}</p>
      {error && <p className="rounded bg-red-50 p-3 text-sm text-red-800">{error}</p>}

      <section className="card space-y-3">
        <h2 className="text-lg font-semibold">{t("batch.step_files")}</h2>
        <label className="block max-w-md">
          <span className="label">{t("batch.name")}</span>
          <input
            className="input"
            maxLength={120}
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder={t("batch.name_hint")}
          />
        </label>
        <p className="text-sm text-stone-600">{t("batch.files_hint", { max, mb: meta?.max_upload_mb ?? 20 })}</p>
        <div className="flex flex-wrap items-end gap-3">
          <label>
            <span className="label">{t("batch.default_type")}</span>
            <select className="input" value={defaultType} onChange={(e) => setDefaultType(e.target.value)}>
              {meta?.article_types.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <label className={`btn-quiet cursor-pointer ${rows.length >= max ? "pointer-events-none opacity-50" : ""}`}>
            {t("batch.choose_files")}
            <input
              type="file"
              multiple
              accept={accept}
              className="hidden"
              disabled={rows.length >= max}
              onChange={(e) => {
                addFiles(e.target.files);
                e.target.value = "";
              }}
            />
          </label>
          <span className="text-sm text-stone-600">{t("batch.files_count", { n: rows.length, max })}</span>
        </div>

        {rows.length > 0 && (
          <ul className="divide-y divide-stone-100 rounded-md border border-stone-200">
            {rows.map((r) => (
              <li key={r.key} className="grid gap-3 p-3 md:grid-cols-[1fr_14rem_auto] md:items-start">
                <div className="min-w-0 space-y-1">
                  <label className="block">
                    <span className="label">{t("batch.label")}</span>
                    <input
                      className="input"
                      maxLength={120}
                      value={r.label}
                      onChange={(e) => update(r.key, { label: e.target.value })}
                      aria-describedby={`${r.key}-file`}
                    />
                  </label>
                  <p id={`${r.key}-file`} className="truncate text-xs text-stone-500">
                    {r.filename}
                    {r.manuscript &&
                      ` · ${languageName(r.manuscript.language)} · ${r.manuscript.word_count.toLocaleString()} ${t("common.words")}`}
                  </p>
                  {r.manuscript?.structure?.title && <p className="truncate text-sm">{r.manuscript.structure.title}</p>}
                  {r.status === "waiting" && <p className="text-sm text-stone-500">{t("batch.waiting")}</p>}
                  {r.status === "uploading" && <p className="text-sm text-stone-500">{t("review.uploading")}</p>}
                  {r.status === "error" && <p className="rounded bg-red-50 p-2 text-sm text-red-800">{r.error}</p>}
                  {r.status === "ready" && (
                    <details>
                      <summary className="cursor-pointer text-sm text-accent">{t("batch.authors_toggle")}</summary>
                      <textarea
                        className="input mt-1 h-16"
                        value={r.authors}
                        onChange={(e) => update(r.key, { authors: e.target.value })}
                        aria-label={t("review.author_names")}
                      />
                      <span className="text-xs text-stone-500">{t("review.author_names_hint")}</span>
                    </details>
                  )}
                </div>
                <label>
                  <span className="label">{t("review.article_type")}</span>
                  <select className="input" value={r.articleType} onChange={(e) => update(r.key, { articleType: e.target.value })}>
                    {meta?.article_types.map((o) => (
                      <option key={o.value} value={o.value}>
                        {o.label}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  className="btn-quiet md:mt-6"
                  disabled={r.status === "waiting" || r.status === "uploading"}
                  onClick={() => remove(r)}
                  title={t("batch.remove_hint")}
                >
                  {t("review.remove")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card space-y-4">
        <h2 className="text-lg font-semibold">{t("batch.step_journals")}</h2>
        <JournalPicker
          chosen={chosen}
          setChosen={setChosen}
          names={names}
          setNames={setNames}
          onBusyChange={setConnecting}
          onError={onError}
        />
      </section>

      <section className="card space-y-3">
        <h2 className="text-lg font-semibold">{t("batch.step_options")}</h2>
        <label className="block max-w-xs">
          <span className="label">{t("review.report_language")}</span>
          <select className="input" value={reportLang} onChange={(e) => setReportLang(e.target.value)}>
            {reportLanguages(meta).map((l) => (
              <option key={l.code} value={l.code}>
                {l.name}
              </option>
            ))}
          </select>
        </label>
      </section>

      <section className="card space-y-3 border-accent/40">
        <h2 className="text-lg font-semibold">{t("review.notice_title")}</h2>
        <p className="text-sm">{meta?.notices.pre_run}</p>
        <p className="text-sm">{t("batch.permission_notice")}</p>
        <p className="text-sm text-stone-600">{meta?.notices.similarity}</p>
        <p className="text-sm text-stone-600">{t("batch.quota_notice", { n: ready.length })}</p>
        <label className="flex items-center gap-2 text-sm font-medium">
          <input type="checkbox" checked={ack} onChange={(e) => setAck(e.target.checked)} />
          {t("review.acknowledge")}
        </label>
        {connecting && <p className="text-sm text-stone-600">{t("review.wait_for_connection")}</p>}
        {pending && <p className="text-sm text-stone-600">{t("batch.wait_for_uploads")}</p>}
        <button
          className="btn"
          disabled={!ack || ready.length === 0 || chosen.length === 0 || busy || connecting || pending}
          onClick={start}
        >
          {busy ? t("review.starting") : t("batch.start", { n: ready.length })}
        </button>
      </section>
    </div>
  );
}
