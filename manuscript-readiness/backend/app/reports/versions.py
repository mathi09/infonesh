"""Version comparison (Section 3 step 7, Section 8): what was fixed, what is still open and what is new.

Two finished reviews are compared journal by journal (the same journal profile in both reviews). Issues are matched
as described in config/versions.yaml. The comparison works on the issue fingerprints and rule codes, which are stored
in clear, so it still works after a manuscript's content was deleted; only the quoted text is then missing.
"""

from __future__ import annotations

import re
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.i18n import t
from app.models.issue import Issue, IssueStatus
from app.models.orm import IssueRecord, JournalProfileVersion, ManuscriptRecord, ReviewRun, RunTarget
from app.reports.builder import SEVERITY_RANK, render_issue
from app.workers.pipeline import record_to_issue


def _norm(text: str | None) -> str:
    return re.sub(r"\W+", " ", (text or "").lower()).strip()


def match_issues(
    earlier: list[Issue], later: list[Issue], quote_similarity: float = 85
) -> tuple[list[tuple[Issue, Issue]], list[Issue], list[Issue]]:
    """Pair issues of two reviews. Returns (pairs, only in the earlier review, only in the later review)."""
    pairs: list[tuple[Issue, Issue]] = []
    left = list(earlier)
    right = list(later)

    def take(pred: Any) -> None:
        nonlocal left, right
        still: list[Issue] = []
        for a in left:
            best, best_score = None, -1.0
            for b in right:
                score = pred(a, b)
                if score is not None and score > best_score:
                    best, best_score = b, score
            if best is None:
                still.append(a)
            else:
                pairs.append((a, best))
                right = [b for b in right if b is not best]
        left = still

    take(lambda a, b: 100.0 if a.fingerprint == b.fingerprint else None)

    def similar_quote(a: Issue, b: Issue) -> float | None:
        qa, qb = _norm(a.location.quote), _norm(b.location.quote)
        if a.rule_code != b.rule_code or not qa or not qb:
            return None
        score = fuzz.ratio(qa, qb)
        return score if score >= quote_similarity else None

    take(similar_quote)

    def same_place(a: Issue, b: Issue) -> float | None:
        if a.rule_code != b.rule_code or _norm(a.location.quote) or _norm(b.location.quote):
            return None
        return 1.0 if a.location.section == b.location.section else None

    take(same_place)
    return pairs, left, right


def _issues(db: Session, target: RunTarget) -> list[Issue]:
    recs = db.scalars(select(IssueRecord).where(IssueRecord.target_id == target.id))
    return sorted((record_to_issue(r) for r in recs), key=lambda i: (SEVERITY_RANK[i.severity], i.module))


def _targets_by_profile(db: Session, run: ReviewRun) -> dict[str, tuple[RunTarget, JournalProfileVersion]]:
    out: dict[str, tuple[RunTarget, JournalProfileVersion]] = {}
    for tg in db.scalars(select(RunTarget).where(RunTarget.run_id == run.id).order_by(RunTarget.position)):
        ver = db.get(JournalProfileVersion, tg.profile_version_id)
        if ver is not None:
            out.setdefault(ver.profile_id, (tg, ver))
    return out


def _delta(a: float | None, b: float | None, threshold: float) -> dict[str, Any]:
    if a is None or b is None:
        return {"before": a, "after": b, "change": None, "direction": "unknown"}
    change = round(b - a, 1)
    direction = "same" if abs(change) < threshold else ("up" if change > 0 else "down")
    return {"before": a, "after": b, "change": change, "direction": direction}


def _run_info(db: Session, run: ReviewRun) -> dict[str, Any]:
    ms = db.get(ManuscriptRecord, run.manuscript_id)
    return {
        "run_id": run.id,
        "created_at": run.created_at.isoformat(),
        "manuscript_id": run.manuscript_id,
        "version_no": ms.version_no if ms else None,
        "version_group_id": ms.version_group_id if ms else None,
        "content_purged": run.content_purged,
    }


def _severity_counts(issues: list[Issue]) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in issues:
        out[i.severity.value] = out.get(i.severity.value, 0) + 1
    return out


def compare_runs(db: Session, earlier: ReviewRun, later: ReviewRun, lang: str, config: dict[str, Any]) -> dict[str, Any]:
    """Per journal: score change, and issues grouped as Fixed, Still open and New."""
    cfg = config.get("versions") or {}
    similarity = float(cfg.get("quote_similarity", 85))
    threshold = float(cfg.get("score_change_threshold", 0.5))
    a_targets, b_targets = _targets_by_profile(db, earlier), _targets_by_profile(db, later)
    journals: list[dict[str, Any]] = []
    for profile_id, (tg_b, ver_b) in b_targets.items():
        if profile_id not in a_targets:
            continue
        tg_a, ver_a = a_targets[profile_id]
        pairs, gone, added = match_issues(_issues(db, tg_a), _issues(db, tg_b), similarity)
        fixed = [render_issue(i, lang, earlier.content_purged) for i in gone]
        still = []
        for a, b in pairs:
            item = render_issue(b, lang, later.content_purged)
            item["earlier_status"] = a.status.value
            item["earlier_status_label"] = t(f"status.{a.status.value}", lang)
            item["earlier_ignore_reason"] = a.ignore_reason if a.status == IssueStatus.IGNORED else None
            item["details_changed"] = a.fingerprint != b.fingerprint
            still.append(item)
        new = [render_issue(i, lang, later.content_purged) for i in added]
        cats_a = {c["category"]: c for c in (tg_a.category_scores or {}).get("categories", [])}
        categories = []
        for c in (tg_b.category_scores or {}).get("categories", []):
            before = cats_a.get(c["category"], {}).get("score")
            categories.append(
                {
                    "category": c["category"],
                    "label": t(f"categories.{c['category']}", lang),
                    **_delta(before, c.get("score"), threshold),
                }
            )
        notes = []
        if ver_a.id != ver_b.id:
            notes.append(t("versions.profile_changed", lang, before=ver_a.version_no, after=ver_b.version_no))
        if earlier.config_hash != later.config_hash:
            notes.append(t("versions.config_changed", lang))
        journals.append(
            {
                "profile_id": profile_id,
                "journal_name": ver_b.data.get("journal_name"),
                "earlier_target_id": tg_a.id,
                "later_target_id": tg_b.id,
                "score": _delta(tg_a.overall_score, tg_b.overall_score, threshold),
                "categories": categories,
                "fixed": fixed,
                "still_open": still,
                "new": new,
                "counts": {
                    "fixed": len(fixed),
                    "still_open": len(still),
                    "new": len(new),
                    "fixed_by_severity": _severity_counts(gone),
                    "new_by_severity": _severity_counts(added),
                },
                "summary": t("versions.summary", lang, fixed=len(fixed), still_open=len(still), new=len(new)),
                "notes": notes,
            }
        )
    names = {pid: v.data.get("journal_name") for pid, (_, v) in {**a_targets, **b_targets}.items()}
    a_info, b_info = _run_info(db, earlier), _run_info(db, later)
    notices = [t("versions.notice", lang)]
    if a_info["version_group_id"] != b_info["version_group_id"]:
        notices.append(t("versions.different_manuscripts", lang))
    if earlier.content_purged or later.content_purged:
        notices.append(t("versions.content_deleted", lang))
    return {
        "earlier": a_info,
        "later": b_info,
        "journals": journals,
        "only_in_earlier": [names[p] for p in a_targets if p not in b_targets],
        "only_in_later": [names[p] for p in b_targets if p not in a_targets],
        "notices": notices,
        "labels": {k: t(f"versions.{k}", lang) for k in ("fixed", "still_open", "new", "score", "earlier", "later")},
    }


def previous_review(db: Session, run: ReviewRun) -> str | None:
    """The latest finished review of an earlier version of the same manuscript, for a quick comparison link."""
    ms = db.get(ManuscriptRecord, run.manuscript_id)
    if ms is None:
        return None
    earlier_ms = select(ManuscriptRecord.id).where(
        ManuscriptRecord.version_group_id == ms.version_group_id, ManuscriptRecord.version_no < ms.version_no
    )
    prev = db.scalars(
        select(ReviewRun)
        .where(ReviewRun.manuscript_id.in_(earlier_ms), ReviewRun.status == "done", ReviewRun.owner_id == run.owner_id)
        .order_by(ReviewRun.created_at.desc())
    ).first()
    return prev.id if prev else None
