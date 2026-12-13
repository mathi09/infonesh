"""A neutral document model for the Word and PDF reports (Section 8 exports).

The report is built once from the same data the web page shows (`build_report`, `build_comparison`), as a list of
simple blocks. `render_docx` and `render_pdf` turn the same blocks into each format, so the two exports always say the
same thing as the screen.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings
from app.core.i18n import has_key, t

SEVERITY_ORDER = ["Critical", "Major", "Minor", "Suggestion"]

# Background colours for cells; each status also has its own word, so colour is never the only signal.
FILL = {
    "clear": "E7F6EC",
    "weak": "FFF6DB",
    "missing": "FDE8E8",
    "broken": "FDE8E8",
    "not_applicable": "F2F2F0",
    "not_assessed": "F2F2F0",
    "pass": "E7F6EC",
    "check": "FFF6DB",
    "fail": "FDE8E8",
    "not_provided": "F2F2F0",
    "header": "EDEBE6",
}


@dataclass
class Heading:
    text: str
    level: int = 1


@dataclass
class Para:
    """A paragraph. Styles: normal, small, note, warning, quote, issue_title, label."""

    text: str
    style: str = "normal"


@dataclass
class Bullets:
    items: list[str]


@dataclass
class KeyValues:
    rows: list[tuple[str, str]]


@dataclass
class Table:
    header: list[str]
    rows: list[list[str]]
    fills: list[list[str | None]] | None = None
    widths: list[float] | None = None  # relative widths


@dataclass
class PageBreak:
    pass


Block = Heading | Para | Bullets | KeyValues | Table | PageBreak


@dataclass
class ExportDocument:
    title: str
    subtitle: str
    lang: str
    blocks: list[Block] = field(default_factory=list)
    footer: str = ""

    def add(self, *blocks: Block) -> None:
        self.blocks.extend(blocks)


def _x(key: str, lang: str, **params: Any) -> str:
    return t(f"export.{key}", lang, **params)


def _dash(value: Any, lang: str) -> str:
    if value is None or value == "" or value == []:
        return _x("not_provided", lang)
    return str(value)


def _date(value: str | None) -> str:
    return (value or "")[:10]


# --------------------------------------------------------------------------------------------------- sections


def _header_block(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    run = report["run"]
    ms = run.get("manuscript") or {}
    doc.add(
        KeyValues(
            [
                (_x("journal", lang), report["journal"]["journal_name"]),
                (_x("article_type", lang), run.get("article_type_label") or ""),
                (_x("manuscript_version", lang), _dash(ms.get("version_no"), lang)),
                (_x("review_finished", lang), _date(run.get("finished_at"))),
                (_x("profile_version", lang), str(report["journal"].get("profile_version") or "")),
                (_x("review_id", lang), run["id"][:8]),
                (_x("config", lang), run.get("config_hash") or ""),
            ]
        )
    )
    if run.get("content_purged"):
        doc.add(Para(_x("purged", lang), "warning"))


def _notices(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    for n in report.get("notices") or []:
        doc.add(Para(n, "note"))


def _score(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    score = report.get("score") or {}
    doc.add(Heading(_x("score_title", lang), 1))
    overall = score.get("overall")
    doc.add(Para(_x("overall_score", lang, score=_dash(overall, lang)), "label"))
    doc.add(Para(score.get("heuristic_notice") or "", "note"))
    rows, fills = [], []
    for c in score.get("categories") or []:
        open_counts = ", ".join(f"{k}: {v}" for k, v in (c.get("open_issues") or {}).items() if v) or "0"
        rows.append([c.get("label", ""), str(c.get("weight", "")), c.get("status_label", ""),
                     _dash(c.get("score"), lang), open_counts])  # fmt: skip
        fills.append([None, None, None, None, None])
    if rows:
        doc.add(
            Table(
                [_x("category", lang), _x("weight", lang), _x("status", lang), _x("score", lang), _x("open_issues", lang)],
                rows,
                fills,
                [3, 1, 2, 1, 3],
            )
        )
    if score.get("explanation"):
        doc.add(Para(score["explanation"], "small"))


def _issue_blocks(issue: dict[str, Any], lang: str, short: bool = False) -> list[Block]:
    sev = issue.get("severity_label") or issue.get("severity")
    blocks: list[Block] = [Para(f"[{sev}] {issue.get('title', '')}", "issue_title")]
    meta = [
        issue.get("module_name"),
        issue.get("evidence_label"),
        issue.get("where") or issue.get("section_name"),
        issue.get("certainty_label"),
        issue.get("status_label"),
    ]
    blocks.append(Para(" · ".join(str(m) for m in meta if m), "small"))
    if issue.get("problem"):
        blocks.append(Para(issue["problem"]))
    quote = (issue.get("location") or {}).get("quote")
    if quote:
        blocks.append(Para(quote, "quote"))
    if short:
        return blocks
    if issue.get("why_it_matters"):
        blocks.append(Para(f"{_x('why', lang)}: {issue['why_it_matters']}"))
    if issue.get("suggested_fix"):
        blocks.append(Para(f"{_x('fix', lang)}: {issue['suggested_fix']}"))
    if issue.get("suggested_rewrite"):
        blocks.append(Para(f"{issue.get('suggested_rewrite_label') or _x('rewrite', lang)}: {issue['suggested_rewrite']}"))
    if issue.get("status") == "Ignored" and issue.get("ignore_reason"):
        blocks.append(Para(f"{_x('ignore_reason', lang)}: {issue['ignore_reason']}", "small"))
    prov = issue.get("profile_provenance") or {}
    if prov.get("url"):
        blocks.append(Para(_x("requirement_source", lang, url=prov["url"], date=_date(prov.get("retrieved_at"))), "small"))
    if issue.get("prompt_version"):
        blocks.append(Para(f"{_x('prompt_version', lang)}: {issue['prompt_version']}", "small"))
    return blocks


def _fix_first(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    items = report.get("fix_before_submitting") or []
    doc.add(Heading(_x("fix_first_title", lang), 1))
    if not items:
        doc.add(Para(_x("fix_first_none", lang)))
        return
    for issue in items:
        doc.add(*_issue_blocks(issue, lang, short=True))


def _journal(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    j = report["journal"]
    doc.add(Heading(_x("journal_title", lang), 1))
    issn = " / ".join(x for x in (j.get("issn_print"), j.get("issn_online")) if x)
    doc.add(
        KeyValues(
            [
                (_x("journal", lang), j.get("journal_name") or ""),
                (_x("publisher", lang), _dash(j.get("publisher"), lang)),
                ("ISSN", _dash(issn, lang)),
                (_x("homepage", lang), _dash(j.get("homepage_url"), lang)),
                (_x("peer_review", lang), _dash(j.get("peer_review_type"), lang)),
                (_x("reference_style", lang), _dash(j.get("reference_style"), lang)),
                (_x("last_verified", lang), _dash(j.get("last_verified_date"), lang)),
                (_x("profile_source", lang), j.get("source_label") or ""),
            ]
        )
    )
    if j.get("stale_warning"):
        doc.add(Para(j["stale_warning"], "warning"))
    for w in j.get("legitimacy_warnings") or []:
        doc.add(Para(w.get("message") or "", "warning"))
    rows = []
    for c in j.get("indexing") or []:
        src = " ".join(x for x in (c.get("source"), _date(c.get("retrieved_at"))) if x)
        rows.append([c.get("label", ""), c.get("status_label", ""), c.get("reason_label") or src or ""])
    if rows:
        doc.add(Heading(_x("indexing", lang), 2))
        doc.add(Table([_x("index", lang), _x("status", lang), _x("source", lang)], rows, None, [2, 2, 4]))
    metrics = j.get("metrics") or []
    if metrics:
        doc.add(Heading(_x("metrics", lang), 2))
        doc.add(
            Table(
                [_x("metric", lang), _x("value", lang), _x("year", lang), _x("source", lang)],
                [
                    [
                        m.get("name", ""),
                        _dash(m.get("value"), lang),
                        _dash(m.get("year"), lang),
                        " ".join(x for x in (m.get("source"), _date(m.get("retrieved_at"))) if x),
                    ]
                    for m in metrics
                ],
                None,
                [2, 1, 1, 4],
            )
        )
    oa = j.get("open_access") or {}
    doc.add(Para(_x("open_access_line", lang, oa=_yes_no(oa.get("is_oa"), lang), doaj=_yes_no(oa.get("in_doaj"), lang))))
    pages = j.get("source_pages") or []
    if pages:
        doc.add(Heading(_x("guideline_pages", lang), 2))
        doc.add(
            Table(
                [_x("page", lang), _x("page_type", lang), _x("retrieved", lang)],
                [[p.get("url", ""), p.get("page_type", ""), _date(p.get("retrieved_at"))] for p in pages],
                None,
                [5, 2, 1.5],
            )
        )
    if j.get("fields_marked_check_labels"):
        doc.add(Para(_x("fields_check", lang, fields=", ".join(j["fields_marked_check_labels"])), "note"))


def _yes_no(value: bool | None, lang: str) -> str:
    if value is None:
        return _x("not_checked", lang)
    return _x("yes" if value else "no", lang)


def _compliance(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    rows, fills = [], []
    for r in report.get("compliance") or []:
        src = _source_label(r.get("provenance") or {}, lang)
        rows.append([r.get("label", ""), r.get("profile_value_label") or _fmt_value(r.get("profile_value"), lang),
                     r.get("result_label", ""), src])  # fmt: skip
        fills.append([None, None, FILL.get(str(r.get("result"))), None])
    if not rows:
        return
    doc.add(Heading(_x("compliance_title", lang), 1))
    doc.add(Table([_x("requirement", lang), _x("journal_value", lang), _x("result", lang), _x("source", lang)],
                  rows, fills, [3, 2.5, 1.5, 3]))  # fmt: skip


def _value_name(key: str, lang: str) -> str:
    return _x(f"values.{key}", lang) if has_key(f"export.values.{key}", lang) else key.replace("_", " ")


def _fmt_value(value: Any, lang: str) -> str:
    """A journal requirement in words, the same way the web report shows it."""
    if value is None or value == "" or value == []:
        return _x("not_provided", lang)
    if isinstance(value, bool):
        return _x("yes" if value else "no", lang)
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if isinstance(value, dict):
        parts = []
        for k, v in value.items():
            if v is None or v is False or v == []:
                continue
            if v is True:
                parts.append(_value_name(k, lang))
            else:
                parts.append(f"{_value_name(k, lang)}: {', '.join(map(str, v)) if isinstance(v, list) else v}")
        return "; ".join(parts) if parts else _x("not_provided", lang)
    return str(value)


def _source_label(prov: dict[str, Any], lang: str) -> str:
    """Where a requirement came from: its page, or how it was entered, with confidence for extracted values."""
    method = prov.get("method") or "manual"
    parts = [prov.get("url") or (_x(f"method.{method}", lang) if has_key(f"export.method.{method}", lang) else method)]
    if prov.get("confirmed_by_user"):
        parts.append(_x("confirmed", lang))
    elif method == "auto_extracted" and prov.get("confidence"):
        parts.append(_x("confidence", lang, c=prov["confidence"]))
    if prov.get("retrieved_at"):
        parts.append(str(prov["retrieved_at"])[:10])
    return ", ".join(parts)


def _golden_thread(doc: ExportDocument, gt: dict[str, Any], lang: str) -> None:
    labels = [s["label"] for s in gt.get("stages") or []]
    doc.add(Heading(_x("golden_thread_title", lang), 2))
    doc.add(Para(gt.get("summary") or "", "label"))
    legend = gt.get("legend") or {}
    doc.add(Para(" · ".join(v for v in legend.values() if v), "small"))
    rows, fills = [], []
    for row in gt.get("rows") or []:
        cells, cell_fills = [row.get("label", "")], [None]
        for c in row.get("cells") or []:
            text = c.get("status_label", "")
            if c.get("summary"):
                text += "\n" + c["summary"]
            if c.get("link_to_next") in ("weak", "broken"):
                text += "\n" + _x("link_to_next", lang, link=c.get("link_label", ""))
            cells.append(text)
            status = c.get("status")
            cell_fills.append(FILL.get("broken" if c.get("link_to_next") == "broken" and status == "clear" else status))
        rows.append(cells)
        fills.append(cell_fills)
    if rows:
        doc.add(Table(["", *labels], rows, fills, [1.2] + [1.0] * len(labels)))


def _ai_review(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    ai = report.get("ai_review") or {}
    labels = ai.get("labels") or {}
    doc.add(Heading(_x("ai_title", lang), 1))
    if not ai.get("available"):
        doc.add(Para(ai.get("not_run") or _x("ai_not_run", lang), "note"))
    else:
        if ai.get("notice"):
            doc.add(Para(ai["notice"], "note"))
        provider = " · ".join(x for x in (ai.get("provider"), ai.get("model")) if x)
        doc.add(KeyValues([(labels.get("provider") or _x("ai_provider", lang), provider)]))
        if ai.get("method_checklists"):
            doc.add(
                Para(f"{labels.get('checklists') or _x('checklists', lang)}: {', '.join(ai['method_checklists'])}", "small")
            )
        if (ai.get("unlocated") or {}).get("label"):
            doc.add(Para(ai["unlocated"]["label"], "small"))
        if ai.get("golden_thread"):
            _golden_thread(doc, ai["golden_thread"], lang)
        contribution = ai.get("contribution")
        if contribution:
            doc.add(Heading(_x("contribution_title", lang), 2))
            doc.add(Bullets([contribution.get("stated_label", ""), contribution.get("beyond_label", "")]))
            if contribution.get("contribution_quote"):
                doc.add(Para(contribution["contribution_quote"], "quote"))
    fit = ai.get("journal_fit") or {}
    doc.add(Heading(_x("fit_title", lang), 2))
    if fit.get("status") == "done":
        doc.add(Para(fit.get("fit_label") or "", "label"))
        for r in fit.get("reasons") or []:
            doc.add(Para(r.get("text", "")))
            if r.get("quote"):
                doc.add(Para(r["quote"], "quote"))
        if fit.get("scope_phrases_matched"):
            doc.add(Para(_x("scope_phrases", lang, phrases="; ".join(fit["scope_phrases_matched"])), "small"))
        for key in ("dropped_label", "source_label", "notice"):
            if fit.get(key):
                doc.add(Para(fit[key], "small"))
    else:
        doc.add(Para(fit.get("reason_label") or fit.get("status_label") or _x("not_checked", lang), "note"))
    usage = ai.get("usage") or {}
    if usage.get("line"):
        doc.add(Para(usage["line"], "small"))


def _issues(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    issues = report.get("issues") or []
    doc.add(Heading(_x("issues_title", lang, n=len(issues)), 1))
    if not issues:
        doc.add(Para(_x("no_issues", lang)))
        return
    for sev in SEVERITY_ORDER:
        group = [i for i in issues if i.get("severity") == sev]
        if not group:
            continue
        doc.add(Heading(f"{group[0].get('severity_label') or sev} ({len(group)})", 2))
        for issue in group:
            doc.add(*_issue_blocks(issue, lang))


def _references(doc: ExportDocument, report: dict[str, Any], lang: str, cfg: dict[str, Any]) -> None:
    rv = report.get("reference_verification") or {}
    stats = report.get("reference_stats") or {}
    doc.add(Heading(rv.get("title") or _x("references_title", lang), 1))
    if rv.get("intro"):
        doc.add(Para(rv["intro"], "note"))
    if not rv.get("available"):
        doc.add(Para(rv.get("reason") or _x("not_checked", lang), "note"))
    else:
        counts = rv.get("counts") or {}
        labels = rv.get("status_labels") or {}
        doc.add(Para(" · ".join(f"{labels.get(k, k)}: {v}" for k, v in counts.items() if v), "label"))
        for kind, n in (rv.get("retractions") or {}).items():
            if n:
                doc.add(Para(f"{(rv.get('retraction_labels') or {}).get(kind, kind)}: {n}", "warning"))
        listed = set(cfg.get("list_reference_statuses") or [])
        width = int(cfg.get("reference_characters", 220))
        rows, fills = [], []
        for r in (rv.get("rows") or [])[: int(cfg.get("max_reference_rows", 300))]:
            if r.get("status") not in listed and not r.get("retraction") and not r.get("doi_problem"):
                continue
            ref = (r.get("reference") or "")[:width]
            extra = [r.get("summary") or ""]
            if r.get("doi_problem_label"):
                extra.append(r["doi_problem_label"])
            if r.get("suggested_doi"):
                extra.append(f"DOI: {r['suggested_doi']}")
            if r.get("retraction"):
                extra.append(r["retraction"].get("status_label") or "")
            rows.append([str(r.get("number", "")), ref, r.get("status_label", ""), "\n".join(x for x in extra if x)])
            fills.append([None, None, "FDE8E8" if r.get("status") == "not_found" or r.get("retraction") else None, None])
        if rows:
            doc.add(Table(["#", _x("reference", lang), _x("status", lang), _x("details", lang)], rows, fills,
                          [0.5, 5, 1.5, 3]))  # fmt: skip
        else:
            doc.add(Para(_x("references_all_verified", lang)))
    if stats:
        doc.add(Heading(_x("reference_stats_title", lang), 2))
        kv = [(_x("total_references", lang), str(stats.get("total", 0)))]
        for key, r in (stats.get("recent") or {}).items():
            kv.append((_x("recent", lang, years=key, from_year=r.get("from_year"),
                          to_year=r.get("to_year")), f"{r.get('count', 0)} ({_dash(r.get('pct'), lang)}%)"))  # fmt: skip
        self_c = stats.get("self_citations")
        if self_c:
            kv.append((_x("self_citations", lang), f"{self_c.get('count', 0)} ({_dash(self_c.get('pct'), lang)}%)"))
        if stats.get("target_journal_references") is not None:
            kv.append((_x("target_journal_refs", lang), str(stats["target_journal_references"])))
        doc.add(KeyValues(kv))
        types = stats.get("types") or {}
        if types:
            doc.add(
                Table(
                    [_x("reference_type", lang), _x("count", lang), "%"],
                    [
                        [_x(f"reference_types.{k}", lang), str(v.get("count", 0)), _dash(v.get("pct"), lang)]
                        for k, v in types.items()
                    ],
                    None,
                    [3, 1, 1],
                )
            )
        hist = stats.get("year_histogram") or {}
        if hist:
            doc.add(Table([_x("year", lang), _x("count", lang)], [[k, str(v)] for k, v in hist.items() if v], None, [1, 1]))


def _simulated(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    sim = (report.get("ai_review") or {}).get("simulated_review")
    if not sim:
        return
    doc.add(Heading(_x("simulated_title", lang), 1))
    doc.add(Para(sim.get("label") or "", "warning"))
    editor = sim.get("editor") or {}
    doc.add(Heading(editor.get("title") or "", 2))
    if editor.get("risk_label"):
        doc.add(Para(editor["risk_label"], "label"))
    for r in editor.get("reasons") or []:
        doc.add(Para(r.get("text", "")))
        if r.get("quote"):
            doc.add(Para(r["quote"], "quote"))
    for key in ("reviewer_1", "reviewer_2"):
        rv = sim.get(key) or {}
        doc.add(Heading(rv.get("title") or "", 2))
        if rv.get("summary"):
            doc.add(Para(rv["summary"]))
        for part in ("major", "minor"):
            comments = rv.get(part) or []
            if comments:
                doc.add(Para(_x(f"{part}_comments", lang), "label"))
                for c in comments:
                    doc.add(Para(c.get("text", "")))
                    if c.get("quote"):
                        doc.add(Para(c["quote"], "quote"))


def _checklist(doc: ExportDocument, report: dict[str, Any], lang: str) -> None:
    cl = report.get("checklist") or {}
    doc.add(Heading(cl.get("title") or _x("checklist_title", lang), 1))
    if not cl.get("available"):
        doc.add(Para(cl.get("reason_label") or "", "note"))
        return
    if cl.get("intro"):
        doc.add(Para(cl["intro"], "note"))
    for item in cl.get("items") or []:
        box = "☑" if item.get("done") else "☐"
        doc.add(Para(f"{box} {item.get('label', '')}: {item.get('status_label', '')}", "issue_title"))
        if item.get("required_label"):
            doc.add(Para(item["required_label"], "small"))
        if item.get("guidance"):
            doc.add(Para(item["guidance"]))
        if item.get("points"):
            doc.add(Bullets([p["text"] + (f' "{p["quote"]}"' if p.get("quote") else "") for p in item["points"]]))
        for d in item.get("details") or []:
            doc.add(Para(d, "small"))
        if item.get("quote"):
            doc.add(Para(item["quote"], "quote"))
        if item.get("note"):
            doc.add(Para(f"{cl.get('note_label') or ''}: {item['note']}", "small"))


def _comparison(doc: ExportDocument, comparison: dict[str, Any], lang: str) -> None:
    doc.add(Heading(_x("comparison_title", lang), 1))
    doc.add(Para(comparison.get("notice") or "", "note"))
    rows = []
    for j in comparison.get("journals") or []:
        counts = j.get("compliance_counts") or {}
        cc = " · ".join(f"{t(f'compliance.{k}', lang)} {v}" for k, v in counts.items() if k in ("pass", "check", "fail"))
        changes = "\n".join(f"- {c.get('label', '')}" for c in j.get("changes") or []) or _x("no_changes", lang)
        rows.append([str(j.get("rank", "")), j.get("journal_name", ""), _dash(j.get("overall_score"), lang),
                     (j.get("scope_fit") or {}).get("label", ""), cc, changes, j.get("effort_label", "")])  # fmt: skip
    doc.add(
        Table(
            [
                "#",
                _x("journal", lang),
                _x("score", lang),
                _x("scope_fit", lang),
                _x("compliance", lang),
                _x("changes", lang),
                _x("effort", lang),
            ],
            rows,
            None,
            [0.4, 2.4, 0.8, 1.1, 1.8, 3.7, 1.4],
        )
    )
    if comparison.get("effort_explanation"):
        doc.add(Para(comparison["effort_explanation"], "small"))


# --------------------------------------------------------------------------------------------------- entry point


def build_export_document(
    report: dict[str, Any], comparison: dict[str, Any] | None, lang: str, config: dict[str, Any]
) -> ExportDocument:
    """The whole report for one journal, with the multi-journal comparison first when there is one."""
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    doc = ExportDocument(
        title=_x("title", lang),
        subtitle=report["journal"]["journal_name"],
        lang=lang,
        footer=_x("footer", lang, system=get_settings().app_name, date=now),
    )
    _header_block(doc, report, lang)
    _notices(doc, report, lang)
    if comparison and len(comparison.get("journals") or []) > 1:
        _comparison(doc, comparison, lang)
    _score(doc, report, lang)
    _fix_first(doc, report, lang)
    _journal(doc, report, lang)
    _compliance(doc, report, lang)
    _ai_review(doc, report, lang)
    _issues(doc, report, lang)
    _references(doc, report, lang, (config.get("exports") or {}).get("report") or {})
    _simulated(doc, report, lang)
    _checklist(doc, report, lang)
    return doc
