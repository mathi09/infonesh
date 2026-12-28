"use client";

import { useState } from "react";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/components/Providers";

/* eslint-disable @typescript-eslint/no-explicit-any */
export type ProfileData = Record<string, any>;

export const EMPTY_PROFILE: ProfileData = {
  journal_name: "",
  publisher: null,
  issn_print: null,
  issn_online: null,
  homepage_url: null,
  peer_review_type: null,
  word_limit: { min: null, max: null },
  title: { max_words: null, max_characters: null },
  abstract: { max_words: null, structured: null, required_headings: [] },
  keywords: { min: null, max: null },
  highlights: { required: null, min_items: null, max_items: null, max_characters_each: null },
  graphical_abstract_required: null,
  required_sections: [],
  required_declarations: [],
  reference_style: null,
  citation_type: null,
  spelling: null,
  ai_use_policy_text: null,
  aims_and_scope_text: null,
  other_rules: [],
  last_verified_date: null,
  verified_by: null,
};

const COUNT_FLAGS = [
  "counts_references",
  "counts_tables",
  "counts_abstract",
  "counts_appendices",
  "counts_captions",
  "counts_footnotes",
  "counts_declarations",
];

const norm = (s: string) =>
  s
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");

/** Manual entry of a journal profile. Empty fields stay empty (null) so the report shows "Not provided". */
export function ProfileForm({
  initial,
  visibility: initialVisibility,
  onSubmit,
  busy,
}: {
  initial: ProfileData;
  visibility: "private" | "shared";
  onSubmit: (profile: ProfileData, visibility: "private" | "shared", note: string) => void;
  busy: boolean;
}) {
  const { t } = useI18n();
  const meta = useMeta();
  const [p, setP] = useState<ProfileData>(() => ({ ...EMPTY_PROFILE, ...structuredClone(initial) }));
  const [visibility, setVisibility] = useState(initialVisibility);
  const [note, setNote] = useState("");

  const set = (path: string, value: unknown) =>
    setP((cur) => {
      const next = structuredClone(cur);
      const keys = path.split(".");
      let node = next;
      for (const k of keys.slice(0, -1)) node = node[k] ??= {};
      node[keys[keys.length - 1]] = value;
      return next;
    });
  const get = (path: string) => path.split(".").reduce<any>((n, k) => (n == null ? undefined : n[k]), p);

  const text = (path: string, label: string, type = "text") => (
    <label>
      <span className="label">{label}</span>
      <input
        className="input"
        type={type}
        value={get(path) ?? ""}
        onChange={(e) => set(path, e.target.value.trim() === "" ? null : e.target.value)}
      />
    </label>
  );
  const num = (path: string, label: string) => (
    <label>
      <span className="label">{label}</span>
      <input
        className="input"
        type="number"
        min={0}
        value={get(path) ?? ""}
        onChange={(e) => set(path, e.target.value === "" ? null : Number(e.target.value))}
      />
    </label>
  );
  // Three states: yes, no, not stated (null). A missing rule is never turned into "no".
  const tri = (path: string, label: string) => (
    <label>
      <span className="label">{label}</span>
      <select
        className="input"
        value={get(path) === true ? "yes" : get(path) === false ? "no" : ""}
        onChange={(e) => set(path, e.target.value === "" ? null : e.target.value === "yes")}
      >
        <option value="">{t("form.unknown")}</option>
        <option value="yes">{t("common.yes")}</option>
        <option value="no">{t("common.no")}</option>
      </select>
    </label>
  );
  const choice = (path: string, label: string, options: [string, string][]) => (
    <label>
      <span className="label">{label}</span>
      <select className="input" value={get(path) ?? ""} onChange={(e) => set(path, e.target.value || null)}>
        <option value="">{t("form.unknown")}</option>
        {options.map(([v, l]) => (
          <option key={v} value={v}>
            {l}
          </option>
        ))}
      </select>
    </label>
  );
  const lines = (path: string, label: string) => (
    <label className="md:col-span-2">
      <span className="label">{label}</span>
      <textarea
        className="input h-24"
        value={(get(path) ?? []).join("\n")}
        onChange={(e) =>
          set(
            path,
            e.target.value
              .split("\n")
              .map((s) => s.trim())
              .filter(Boolean),
          )
        }
      />
    </label>
  );
  const longText = (path: string, label: string) => (
    <label className="md:col-span-2">
      <span className="label">{label}</span>
      <textarea
        className="input h-28"
        value={get(path) ?? ""}
        onChange={(e) => set(path, e.target.value.trim() === "" ? null : e.target.value)}
      />
    </label>
  );

  const declarations: string[] = p.required_declarations ?? [];
  const kinds = meta?.declaration_kinds ?? [];
  const isChecked = (kind: string, label: string) => declarations.some((d) => norm(d) === kind || norm(d) === norm(label));
  const toggleDecl = (kind: string, label: string) =>
    set(
      "required_declarations",
      isChecked(kind, label) ? declarations.filter((d) => norm(d) !== kind && norm(d) !== norm(label)) : [...declarations, kind],
    );

  const group = (title: string, children: React.ReactNode) => (
    <fieldset className="card grid gap-4 md:grid-cols-2">
      <legend className="px-1 font-serif text-lg font-semibold">{title}</legend>
      {children}
    </fieldset>
  );

  return (
    <form
      className="space-y-5"
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(p, visibility, note);
      }}
    >
      <p className="rounded bg-accent-soft p-3 text-sm text-accent">{t("profiles.manual_note")}</p>
      {group(
        t("form.identity"),
        <>
          <label className="md:col-span-2">
            <span className="label">{t("form.journal_name")} *</span>
            <input className="input" required value={p.journal_name} onChange={(e) => set("journal_name", e.target.value)} />
          </label>
          {text("publisher", t("form.publisher"))}
          {text("homepage_url", t("form.homepage_url"), "url")}
          {text("issn_print", t("form.issn_print"))}
          {text("issn_online", t("form.issn_online"))}
          <label>
            <span className="label">{t("form.visibility")}</span>
            <select className="input" value={visibility} onChange={(e) => setVisibility(e.target.value as "private" | "shared")}>
              <option value="private">{t("form.private")}</option>
              <option value="shared">{t("form.shared")}</option>
            </select>
          </label>
        </>,
      )}
      {group(
        t("form.review"),
        <>
          {choice("peer_review_type", t("form.peer_review_type"), [
            ["single-blind", "Single-blind"],
            ["double-blind", "Double-blind"],
            ["open", "Open"],
          ])}
          {text("reference_style", t("form.reference_style"))}
          {choice("citation_type", t("form.citation_type"), [
            ["author-date", t("form.author_date")],
            ["numeric", t("form.numeric")],
          ])}
          {choice("spelling", t("form.spelling"), [
            ["UK", "UK"],
            ["US", "US"],
            ["any", t("form.any")],
          ])}
        </>,
      )}
      {group(
        t("form.length"),
        <>
          {num("word_limit.min", t("form.word_min"))}
          {num("word_limit.max", t("form.word_max"))}
          <div className="md:col-span-2">
            <span className="label">{t("form.counts")}</span>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{COUNT_FLAGS.map((f) => tri(`word_limit.${f}`, t(`form.${f}`)))}</div>
          </div>
          {num("title.max_words", t("form.title_words"))}
          {num("title.max_characters", t("form.title_chars"))}
          {num("keywords.min", t("form.keywords_min"))}
          {num("keywords.max", t("form.keywords_max"))}
        </>,
      )}
      {group(
        t("form.abstract"),
        <>
          {num("abstract.max_words", t("form.abstract_words"))}
          {tri("abstract.structured", t("form.structured"))}
          {lines("abstract.required_headings", t("form.headings"))}
        </>,
      )}
      {group(
        t("form.highlights"),
        <>
          {tri("highlights.required", t("form.highlights_required"))}
          {num("highlights.min_items", t("form.hl_min"))}
          {num("highlights.max_items", t("form.hl_max"))}
          {num("highlights.max_characters_each", t("form.hl_chars"))}
          {tri("graphical_abstract_required", t("form.graphical_abstract"))}
        </>,
      )}
      {group(
        t("form.requirements"),
        <>
          <div className="md:col-span-2">
            <span className="label">{t("form.required_declarations")}</span>
            <div className="grid gap-1 sm:grid-cols-2">
              {kinds.map((k) => (
                <label key={k.value} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={isChecked(k.value, k.label)} onChange={() => toggleDecl(k.value, k.label)} />
                  {k.label}
                </label>
              ))}
            </div>
          </div>
          {lines("required_sections", t("form.required_sections"))}
        </>,
      )}
      {group(
        t("form.texts"),
        <>
          {longText("ai_use_policy_text", t("form.ai_policy"))}
          {longText("aims_and_scope_text", t("form.aims_scope"))}
          {lines("other_rules", t("form.other_rules"))}
        </>,
      )}
      {group(
        t("form.verification"),
        <>
          {text("last_verified_date", t("form.last_verified"), "date")}
          {text("verified_by", t("form.verified_by"))}
          <label className="md:col-span-2">
            <span className="label">{t("profiles.change_note")}</span>
            <input className="input" value={note} onChange={(e) => setNote(e.target.value)} />
          </label>
        </>,
      )}
      <button className="btn" disabled={busy || !p.journal_name.trim()}>
        {t("common.save")}
      </button>
    </form>
  );
}
