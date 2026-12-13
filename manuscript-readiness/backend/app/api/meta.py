"""Reference data for the UI: languages, article types, section kinds, notices, limits."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from app.ai.providers import ai_status
from app.checks.registry import AI_STEPS, LATER_MODULES, REFERENCE_STEPS, RULE_MODULES
from app.core.config import Settings, get_settings
from app.core.i18n import available_locales, t
from app.core.security import UPLOAD_EXTENSIONS
from app.core.yaml_config import load_config
from app.models.settings import ArticleType
from app.parsing.structure import relabel_kinds

router = APIRouter(prefix="/api", tags=["meta"])


def pre_run_notice(lang: str) -> str:
    """Section 4.7: what leaves the server during a run, as this server is configured right now."""
    settings = get_settings()
    ai = ai_status(settings)
    parts = [
        t("report.pre_run_notice", lang, days=settings.retention_days),
        t("report.pre_run_refs_on" if settings.contact_email.strip() else "report.pre_run_refs_off", lang),
        t("report.pre_run_ai_on", lang, provider=ai["provider"], model=ai["model"])
        if ai["available"]
        else t("report.pre_run_ai_off", lang),
    ]
    return " ".join(parts)


@router.get("/health")
def health() -> dict[str, str]:
    """Liveness check."""
    return {"status": "ok"}


@router.get("/meta")
def meta(lang: str = "en") -> dict[str, Any]:
    """Labels and limits the UI needs, in the requested language."""
    settings = get_settings()
    config = load_config()
    lang = lang if lang in available_locales() else "en"
    kinds = list((config["headings"].get("kinds") or {}).keys())
    return {
        # A name set in .env or on the Admin page wins over the translated working name.
        "app_name": settings.app_name
        if settings.app_name != Settings.model_fields["app_name"].default
        else t("app.name", lang),
        "locales": available_locales(),
        "article_types": [{"value": a.value, "label": t(f"article_types.{a.value}", lang)} for a in ArticleType],
        # Labels for every section kind the parser can report; relabel_kinds are the ones a user may choose.
        "section_kinds": [
            {"value": k, "label": t(f"sections.{k}", lang)} for k in ["title", "front_matter", *kinds, "other", "none"]
        ],
        "relabel_kinds": [{"value": k, "label": t(f"sections.{k}", lang)} for k in relabel_kinds(config)],
        "declaration_kinds": [
            {"value": k, "label": t(f"sections.{k}", lang)} for k in config["headings"].get("declaration_kinds") or []
        ],
        "modules": [{"code": m.code, "name": t(f"modules.{m.code}", lang), "phase": 1} for m in RULE_MODULES]
        + [{"code": c, "name": t(f"modules.{c}", lang), "phase": 3} for c in REFERENCE_STEPS]
        + [{"code": c, "name": t(f"modules.{c}", lang), "phase": 4} for c in AI_STEPS]
        + [{"code": c, "name": t(f"modules.{c}", lang), "phase": ph} for c, ph in LATER_MODULES],
        "max_journals_per_run": settings.max_journals_per_run,
        "max_batch_size": settings.max_batch_size,
        "max_upload_mb": settings.max_upload_mb,
        "upload_extensions": list(UPLOAD_EXTENSIONS),
        "retention_days": settings.retention_days,
        "password_min_length": settings.password_min_length,
        "config_hash": config.config_hash,
        "notices": {
            "pre_run": pre_run_notice(lang),
            "similarity": t("report.notice_similarity", lang),
            "style": t("report.notice_style", lang),
            "heuristic": t("report.heuristic_notice", lang),
        },
    }
