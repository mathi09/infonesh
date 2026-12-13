"use client";

import { useI18n } from "@/lib/i18n";

/** Shows where a requirement or page came from: a link for a web page, plain words for text the user supplied. */
export function SourceRef({ url, label }: { url?: string | null; label?: string | null }) {
  const { t } = useI18n();
  if (!url) return <span>{t("common.not_provided")}</span>;
  if (url.startsWith("http")) {
    return (
      <a className="break-all text-accent underline" href={url} target="_blank" rel="noreferrer">
        {label || url}
      </a>
    );
  }
  const kind = url.split(" ")[0];
  if (kind === "manual_paste" || kind === "manual_upload") return <span>{t(`source_ref.${kind}`)}</span>;
  return <span className="break-all">{url}</span>;
}

/** "adapter:springer+browser" becomes "the publisher adapter (springer) (read in a headless browser)". */
export function useFoundByLabel() {
  const { t } = useI18n();
  return (code: string | null | undefined): string => {
    if (!code) return "";
    const browser = code.endsWith("+browser");
    const base = browser ? code.slice(0, -"+browser".length) : code;
    const [kind, detail] = base.split(":");
    const known = ["doaj", "adapter", "crawler", "linked", "manual_paste", "manual_upload"];
    let text = known.includes(kind) ? t(`found_by.${kind}`, { name: detail ?? "" }) : base;
    if (browser) text += ` ${t("found_by.browser")}`;
    return text;
  };
}
