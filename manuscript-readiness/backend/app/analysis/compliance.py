"""Journal compliance layer: pass / check / fail per profile requirement.

Modules only return issues; this layer maps requirements (config/requirements.yaml) to rule codes,
so check modules keep the single run(...) -> list[Issue] interface.
"""

from __future__ import annotations

from typing import Any

from app.core.yaml_config import ConfigBundle
from app.models.issue import Certainty, Issue, Severity
from app.models.profile import JournalProfile


def profile_value(profile: JournalProfile, dotted: str) -> Any:
    """Read a dotted field from the profile ('abstract.max_words')."""
    node: Any = profile
    for part in dotted.split("."):
        node = getattr(node, part, None)
        if node is None:
            return None
    if hasattr(node, "model_dump"):
        return node.model_dump(mode="json")
    return node


def _empty(value: Any) -> bool:
    return value is None or value == [] or value == "" or value == {}


def _matches(rule_code: str, prefixes: list[str]) -> bool:
    return any(rule_code == p or rule_code.startswith(p + ".") for p in prefixes)


def evaluate_compliance(profile: JournalProfile, issues: list[Issue], config: ConfigBundle) -> list[dict[str, Any]]:
    """One row per requirement with its result and the issues behind it."""
    rows: list[dict[str, Any]] = []
    for key, req in (config.get("requirements", {}).get("requirements") or {}).items():
        field = req["field"]
        present = any(not _empty(profile_value(profile, f)) for f in req.get("present_if") or [field])
        applies = all(profile_value(profile, f) == v for f, v in (req.get("applies_if") or {}).items())
        matched = [i for i in issues if _matches(i.rule_code, req.get("rules") or [])]
        if not present:
            result = "not_provided"
        elif not applies:
            result = "not_applicable"
        elif any(i.certainty == Certainty.CONFIRMED and i.severity != Severity.SUGGESTION for i in matched):
            result = "fail"
        elif matched:
            result = "check"
        else:
            result = "pass"
        prov = profile.provenance_for(field)
        rows.append(
            {
                "requirement": key,
                "field": field,
                "result": result,
                "profile_value": profile_value(profile, field),
                "issue_ids": [i.id for i in matched],
                "provenance": {
                    "method": prov.method,
                    "url": prov.url,
                    "confidence": prov.confidence,
                    "confirmed_by_user": prov.confirmed_by_user,
                    "retrieved_at": prov.retrieved_at.isoformat() if prov.retrieved_at else None,
                },
            }
        )
    return rows


def compliance_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    """Pass / check / fail counts for the multi-journal comparison (Phase 2)."""
    counts = {"pass": 0, "check": 0, "fail": 0, "not_provided": 0, "not_applicable": 0}
    for r in rows:
        counts[r["result"]] = counts.get(r["result"], 0) + 1
    return counts
