"""A13 Blind review readiness (runs when the profile says double-blind)."""

from __future__ import annotations

import re

from app.checks.base import CheckModule, citation_spans, in_spans, make_issue, requirement_certainty
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import CheckSettings

EMAIL = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
ORCID = re.compile(r"\b\d{4}-\d{4}-\d{4}-\d{3}[\dX]\b|orcid\.org/", re.IGNORECASE)
METADATA_FIELDS = ("author", "last_modified_by", "company", "manager")


class BlindReviewCheck(CheckModule):
    """Author names, affiliations, emails, ORCID, grant numbers, self-identifying phrases, metadata."""

    code = "A13"
    journal_dependent = True

    def run(self, manuscript: Manuscript, profile: JournalProfile | None, settings: CheckSettings) -> list[Issue]:
        if profile is None or profile.peer_review_type != "double-blind":
            return []
        ms, cfg = manuscript, settings.config
        cert = requirement_certainty(profile, "peer_review_type")
        common = {"profile": profile, "profile_field": "peer_review_type", "certainty": cert}
        si = cfg.get("self_identifying", {})
        refs = ms.excluded_pars(("references",))
        cites = citation_spans(ms)
        pars = [p for p in ms.paragraphs if p.index not in refs and p.text.strip()]
        issues: list[Issue] = []

        for name in settings.author_names:
            name = " ".join(name.split())
            if len(name) < 3:
                continue
            pattern = r"\s+".join(re.escape(part) for part in name.split())
            rx = re.compile(rf"(?<!\w){pattern}(?!\w)", re.IGNORECASE)
            for p in pars:
                m = next((m for m in rx.finditer(p.text) if not in_spans(m.start(), cites.get(p.index, []))), None)
                if m:
                    issues.append(
                        make_issue(
                            self.code,
                            "A13.author_name_in_text",
                            ms,
                            settings,
                            par_index=p.index,
                            start=m.start(),
                            end=m.end(),
                            params={"name": name},
                            **common,
                        )
                    )
                    break
        for p in pars:
            for m in EMAIL.finditer(p.text):
                issues.append(
                    make_issue(
                        self.code,
                        "A13.email_in_text",
                        ms,
                        settings,
                        par_index=p.index,
                        start=m.start(),
                        end=m.end(),
                        **common,
                    )
                )
            for m in ORCID.finditer(p.text):
                issues.append(
                    make_issue(
                        self.code,
                        "A13.orcid_in_text",
                        ms,
                        settings,
                        par_index=p.index,
                        start=m.start(),
                        end=m.end(),
                        **common,
                    )
                )
        aff_scope = ms.excluded_pars(("title", "front_matter", "acknowledgements")) | {
            p.index for p in ms.paragraphs if p.part in ("footnote", "endnote")
        }
        aff_rx = [re.compile(rf"\b{t}\b") for t in si.get("affiliation_terms") or []]
        for i in sorted(aff_scope):
            p = ms.paragraphs[i]
            m = next((m for rx in aff_rx for m in rx.finditer(p.text)), None)
            if m:
                issues.append(
                    make_issue(
                        self.code,
                        "A13.affiliation_in_text",
                        ms,
                        settings,
                        par_index=i,
                        start=m.start(),
                        end=m.end(),
                        **common,
                    )
                )
        grant_rx = [re.compile(g) for g in si.get("grant_patterns") or []]
        for p in pars:
            m = next((m for rx in grant_rx for m in rx.finditer(p.text)), None)
            if m:
                issues.append(
                    make_issue(
                        self.code,
                        "A13.grant_number",
                        ms,
                        settings,
                        par_index=p.index,
                        start=m.start(),
                        end=m.end(),
                        **common,
                    )
                )
        for lang in ("en", "ms"):
            for phrase in (si.get("phrases") or {}).get(lang) or []:
                rx = re.compile(rf"(?<!\w){re.escape(phrase)}(?!\w)", re.IGNORECASE)
                for p in pars:
                    for m in rx.finditer(p.text):
                        issues.append(
                            make_issue(
                                self.code,
                                "A13.self_identifying_phrase",
                                ms,
                                settings,
                                par_index=p.index,
                                start=m.start(),
                                end=m.end(),
                                params={"phrase": phrase},
                                **common,
                            )
                        )
        generic = {g.strip().lower() for g in cfg.get_path("thresholds:blind_review.generic_metadata_values", []) or []}
        for field in METADATA_FIELDS:
            value = (getattr(ms.properties, field) or "").strip()
            if value and value.lower() not in generic:
                issues.append(
                    make_issue(
                        self.code,
                        "A13.metadata_identity",
                        ms,
                        settings,
                        section="metadata",
                        params={"field": field, "value": value},
                        message_key={"pdf": "A13.metadata_identity_pdf", "latex": "A13.metadata_identity_latex"}.get(
                            ms.source_format
                        ),
                        **common,
                    )
                )
        for kind, names in (("comments", ms.properties.comment_authors), ("revisions", ms.properties.revision_authors)):
            real = [n for n in names if n.strip().lower() not in generic]
            if real:
                issues.append(
                    make_issue(
                        self.code,
                        "A13.comment_or_revision_author",
                        ms,
                        settings,
                        section="metadata",
                        params={"kind": kind, "names": real},
                        message_key="A13.comment_or_revision_author_pdf" if ms.source_format == "pdf" else None,
                        **common,
                    )
                )
        return issues
