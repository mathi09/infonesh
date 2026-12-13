"""Pre-submission checklist (Section 8): cover letter points, suggested reviewers, ORCID, CRediT, data availability,
AI use disclosure and permissions for reused figures.

Two steps:
- `detect_checklist` runs in the pipeline, while the manuscript is available. It records what was found in the
  manuscript (with a short quote and the paragraph) and what the journal profile requires. The result is stored
  encrypted with the run target, because it quotes the manuscript.
- `render_checklist` runs when the report is built. It adds the labels in the report language, the cover letter
  points (which use the AI review results when there are any) and what the user ticked.

The checklist never invents content: it does not suggest reviewer names, and cover letter points only repeat what
the manuscript and the report already say.
"""

from __future__ import annotations

import re
from typing import Any

from app.checks.rules.a04_declarations import back_matter_pars, normalise_kind
from app.core.i18n import has_key, t
from app.core.yaml_config import ConfigBundle
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile

QUOTE_WORDS = 30


def _quote(text: str, start: int = 0, words: int = QUOTE_WORDS) -> str:
    """Up to `words` words of `text` starting near character `start`."""
    if start:
        cut = text.rfind(" ", 0, start)
        text = text[cut + 1 if cut >= 0 else 0 :]
    parts = text.split()
    return " ".join(parts[:words]) + (" ..." if len(parts) > words else "")


def declaration_location(ms: Manuscript, kind: str, cfg: dict[str, Any], pars: list[int]) -> int | None:
    """Paragraph of the declaration: its heading, or the first back-matter paragraph matching a pattern."""
    for s in ms.sections:
        if s.kind == kind:
            return s.heading_par if s.heading_par is not None else s.start_par
    for pattern in (cfg.get("patterns") or {}).get(kind, []):
        rx = re.compile(pattern, re.IGNORECASE)
        for i in pars:
            if rx.search(ms.paragraphs[i].text):
                return i
    return None


def _required_declarations(profile: JournalProfile, aliases: dict[str, list[str]]) -> set[str]:
    return {normalise_kind(raw, aliases) for raw in profile.required_declarations}


def detect_checklist(ms: Manuscript, profile: JournalProfile, config: ConfigBundle) -> dict[str, Any]:
    """What the manuscript contains for each checklist item. Stored with the run target (encrypted)."""
    cfg = config.get("checklist") or {}
    dcfg = config.get("declarations") or {}
    aliases = dcfg.get("aliases") or {}
    decl_kinds = set((config.get("headings") or {}).get("declaration_kinds") or [])
    pars = back_matter_pars(ms, decl_kinds)
    required = _required_declarations(profile, aliases)
    out: dict[str, Any] = {"version": 1, "items": {}}

    for item, kind in (cfg.get("declarations") or {}).items():
        par = declaration_location(ms, kind, dcfg, pars)
        out["items"][item] = {
            "found": par is not None,
            "par_index": par,
            "quote": _quote(ms.paragraphs[par].text) if par is not None else None,
            "required": kind in required,
            "declaration": kind,
        }

    orcid = {"found": False, "par_index": None, "quote": None}
    for pattern in cfg.get("orcid_patterns") or []:
        rx = re.compile(pattern, re.IGNORECASE)
        hit = next(((p, m) for p in ms.paragraphs if (m := rx.search(p.text))), None)
        if hit:
            p, m = hit
            orcid = {"found": True, "par_index": p.index, "quote": _quote(p.text, m.start(), 12)}
            break
    out["items"]["orcid"] = orcid

    reuse_rx = [re.compile(p, re.IGNORECASE) for p in cfg.get("reuse_patterns") or []]
    reused: list[dict[str, Any]] = []
    for ft in ms.figures_tables:
        texts = [(ft.caption_par, ft.caption_text)]
        nxt = ft.caption_par + 1
        if nxt < len(ms.paragraphs) and ms.paragraphs[nxt].text.strip():
            texts.append((nxt, ms.paragraphs[nxt].text))
        for par, text in texts:
            m = next((m for rx in reuse_rx if (m := rx.search(text))), None)
            if m:
                reused.append({"label": ft.label, "kind": ft.kind, "par_index": par, "quote": _quote(text, 0, 20)})
                break
    limit = int(cfg.get("max_reuse_listed", 10))
    out["items"]["figure_permissions"] = {
        "found": bool(reused),
        "items": reused[:limit],
        "more": max(0, len(reused) - limit),
        "figures_and_tables": len(ms.figures_tables),
    }
    out["word_count"] = ms.word_counts.get("total_all", 0)
    out["double_blind"] = (profile.peer_review_type or "") == "double-blind"
    return out


# ---------------------------------------------------------------------------------------------------------- render


def _label(key: str, lang: str, **params: Any) -> str:
    return t(f"checklist.{key}", lang, **params)


def _status(status: str, lang: str) -> dict[str, str]:
    return {"status": status, "status_label": _label(f"status.{status}", lang)}


def _required_label(required: bool | None, journal: str, lang: str) -> str:
    if required is None:
        return _label("required.unknown", lang)
    return _label("required.yes" if required else "required.not_listed", lang, journal=journal)


def _cover_letter_points(
    detected: dict[str, Any], profile: JournalProfile, ai_review: dict[str, Any] | None, fit: dict[str, Any] | None,
    article_type_label: str, lang: str,
) -> list[dict[str, Any]]:  # fmt: skip
    """Points to cover in the cover letter, from what the manuscript and the report already say."""
    points: list[dict[str, Any]] = [
        {"text": _label("cover.journal_and_type", lang, journal=profile.journal_name, article_type=article_type_label)}
    ]
    phrases = (fit or {}).get("scope_phrases_matched") or []
    if (fit or {}).get("status") == "done" and phrases:
        points.append({"text": _label("cover.fit_matched", lang, phrases="; ".join(phrases[:5]))})
    else:
        points.append({"text": _label("cover.fit_unknown", lang)})
    contribution = (ai_review or {}).get("contribution") or {}
    if contribution.get("contribution_quote"):
        points.append(
            {
                "text": _label("cover.contribution_quoted", lang),
                "quote": contribution["contribution_quote"],
                "quote_unverified": bool(contribution.get("quote_unverified")),
            }
        )
    else:
        points.append({"text": _label("cover.contribution", lang)})
    points.append({"text": _label("cover.originality", lang)})
    points.append({"text": _label("cover.approval", lang)})
    points.append({"text": _label("cover.funding_conflicts", lang)})
    if detected.get("double_blind"):
        points.append({"text": _label("cover.anonymised", lang)})
    ai = (detected.get("items") or {}).get("ai_disclosure") or {}
    if ai.get("found") or ai.get("required"):
        points.append({"text": _label("cover.ai_use", lang)})
    return points


def render_checklist(
    detected: dict[str, Any] | None,
    state: dict[str, Any] | None,
    profile: JournalProfile,
    ai_review: dict[str, Any] | None,
    fit: dict[str, Any] | None,
    article_type_label: str,
    order: list[str],
    lang: str,
    purged: bool = False,
) -> dict[str, Any]:
    """The checklist as the report shows it."""
    state = state or {}
    journal = profile.journal_name
    base = {
        "title": _label("title", lang),
        "intro": _label("intro", lang),
        "done_label": _label("done", lang),
        "note_label": _label("note", lang),
    }
    if detected is None:
        reason = "content_deleted" if purged else "not_recorded"
        return {**base, "available": False, "reason_label": _label(f"unavailable.{reason}", lang), "items": []}
    found = detected.get("items") or {}
    items: list[dict[str, Any]] = []
    for item_id in order:
        entry: dict[str, Any] = {
            "id": item_id,
            "label": _label(f"items.{item_id}.label", lang),
            "guidance": _label(f"items.{item_id}.guidance", lang),
            "done": bool((state.get(item_id) or {}).get("done")),
            "note": (state.get(item_id) or {}).get("note") or "",
            "details": [],
            "quote": None,
            "par_index": None,
            "points": [],
        }
        info = found.get(item_id) or {}
        if item_id == "cover_letter":
            entry.update(_status("prepare", lang))
            entry["points"] = _cover_letter_points(detected, profile, ai_review, fit, article_type_label, lang)
            entry["required_label"] = _label("required.cover_letter", lang)
        elif item_id == "suggested_reviewers":
            entry.update(_status("prepare", lang))
            entry["required_label"] = _required_label(None, journal, lang)
            entry["details"].append(_label("items.suggested_reviewers.no_names", lang))
        elif item_id == "orcid":
            entry.update(_status("found" if info.get("found") else "not_found", lang))
            entry["required_label"] = _required_label(None, journal, lang)
            entry["quote"], entry["par_index"] = info.get("quote"), info.get("par_index")
            if info.get("found") and detected.get("double_blind"):
                entry["details"].append(_label("items.orcid.blind_warning", lang))
        elif item_id == "figure_permissions":
            reused = info.get("items") or []
            if not info.get("figures_and_tables"):
                entry.update(_status("not_applicable", lang))
            else:
                entry.update(_status("review" if reused else "none_marked", lang))
            entry["required_label"] = _label("required.permissions", lang)
            for r in reused:
                entry["details"].append(_label("items.figure_permissions.reused", lang, label=r["label"], quote=r["quote"]))
            if info.get("more"):
                entry["details"].append(_label("items.figure_permissions.more", lang, n=info["more"]))
        else:  # declarations: credit, data_availability, ai_disclosure
            required = bool(info.get("required"))
            if info.get("found"):
                entry.update(_status("found", lang))
            else:
                entry.update(_status("missing" if required else "not_found", lang))
            entry["required_label"] = _required_label(required, journal, lang)
            entry["quote"], entry["par_index"] = info.get("quote"), info.get("par_index")
            kind = info.get("declaration")
            if kind and has_key(f"sections.{kind}", lang):
                entry["declaration_label"] = t(f"sections.{kind}", lang)
        if purged:
            entry["quote"] = None
            entry["details"] = [d for d in entry["details"] if item_id != "figure_permissions"]
            for p in entry["points"]:
                p.pop("quote", None)
        items.append(entry)
    done = sum(1 for i in items if i["done"])
    return {
        **base,
        "available": True,
        "items": items,
        "progress_label": _label("progress", lang, done=done, total=len(items)),
    }
