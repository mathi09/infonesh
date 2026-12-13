"use client";

import { useEffect, useState } from "react";
import { api, errorText } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { ConnectorJob, TemplateInfo } from "@/lib/types";

/** Section 6.3 step 5: paste the guidelines or upload the page saved as PDF. Templates come last (6.6). */
export function ManualFallback({
  profileId,
  canEdit,
  onJob,
  onTemplate,
}: {
  profileId: string;
  canEdit: boolean;
  onJob: (job: ConnectorJob) => void;
  onTemplate: () => void;
}) {
  const { t, locale } = useI18n();
  const [text, setText] = useState("");
  const [templates, setTemplates] = useState<TemplateInfo[]>([]);
  const [template, setTemplate] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .get<TemplateInfo[]>("/api/journals/templates")
      .then(setTemplates)
      .catch(() => setTemplates([]));
  }, []);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await fn();
    } catch (e) {
      setError(errorText(e, locale));
    } finally {
      setBusy(false);
    }
  }

  const sendText = () =>
    run(async () => {
      onJob(await api.post<ConnectorJob>(`/api/profiles/${profileId}/manual-text`, { text }));
      setText("");
    });

  const sendFile = (file: File | undefined) =>
    file &&
    run(async () => {
      const form = new FormData();
      form.append("file", file);
      onJob(await api.upload<ConnectorJob>(`/api/profiles/${profileId}/manual-file`, form));
    });

  const useTemplate = () =>
    run(async () => {
      await api.post(`/api/profiles/${profileId}/template`, { template_id: template });
      onTemplate();
    });

  if (!canEdit) return <p className="text-sm text-stone-600">{t("manual.not_owner")}</p>;
  const chosen = templates.find((x) => x.id === template);
  return (
    <div className="space-y-4 text-sm">
      {error && <p className="rounded bg-red-50 p-2 text-red-800">{error}</p>}
      <div className="space-y-2">
        <h3 className="font-semibold">{t("manual.paste_title")}</h3>
        <p className="text-stone-600">{t("manual.paste_hint")}</p>
        <textarea className="input h-40" value={text} onChange={(e) => setText(e.target.value)} />
        <button className="btn" disabled={busy || text.trim().split(/\s+/).length < 20} onClick={sendText}>
          {t("manual.paste_send")}
        </button>
      </div>
      <div className="space-y-2">
        <h3 className="font-semibold">{t("manual.upload_title")}</h3>
        <p className="text-stone-600">{t("manual.upload_hint")}</p>
        <label className="btn-quiet cursor-pointer">
          {t("manual.upload_choose")}
          <input
            type="file"
            className="hidden"
            accept=".pdf,.html,.htm,.docx,.txt"
            disabled={busy}
            onChange={(e) => sendFile(e.target.files?.[0])}
          />
        </label>
      </div>
      <div className="space-y-2 rounded-md bg-stone-50 p-3">
        <h3 className="font-semibold">{t("manual.template_title")}</h3>
        <p className="text-stone-600">{t("manual.template_hint")}</p>
        <div className="flex flex-wrap items-center gap-2">
          <select className="rounded border border-stone-300 px-2 py-1" value={template} onChange={(e) => setTemplate(e.target.value)}>
            <option value="">{t("manual.template_choose")}</option>
            {templates.map((x) => (
              <option key={x.id} value={x.id}>
                {x.label}
              </option>
            ))}
          </select>
          <button className="btn-quiet" disabled={busy || !template} onClick={useTemplate}>
            {t("manual.template_apply")}
          </button>
        </div>
        {chosen?.note && <p className="text-xs text-stone-500">{chosen.note}</p>}
        <p className="text-xs font-medium text-amber-900">{t("manual.template_label")}</p>
      </div>
    </div>
  );
}
