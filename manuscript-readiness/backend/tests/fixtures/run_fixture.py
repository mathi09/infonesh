"""Helpers to run the rule modules on a generated fixture (used by tests and for manual inspection)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from app.core.yaml_config import load_config
from app.models.issue import Issue
from app.models.manuscript import Manuscript
from app.models.profile import JournalProfile
from app.models.settings import ArticleType, CheckSettings
from app.parsing.parse import parse_docx
from app.workers.pipeline import review_manuscript
from tests.fixtures.build_fixtures import Spec, build_one
from tests.refs_fakes import fake_verification

HERE = Path(__file__).resolve().parent


def load_profile(name: str) -> JournalProfile:
    """A fixture journal profile (fictional journals)."""
    return JournalProfile.model_validate(json.loads((HERE / "profiles" / f"{name}.json").read_text("utf-8")))


def review_spec(spec: Spec, planted: bool) -> tuple[Manuscript, list[Issue]]:
    """Build the fixture in memory, parse it and run every rule module."""
    config = load_config()
    ms = parse_docx(build_one(spec, planted), config)
    settings = CheckSettings(
        article_type=ArticleType(spec.article_type),
        manuscript_language=ms.language,
        author_names=spec.author_names,
        current_year=2026,
        config=config,
    )
    settings.reference_verification = fake_verification(ms, config)
    return ms, review_manuscript(ms, load_profile(spec.profile), settings)


if __name__ == "__main__":  # pragma: no cover
    from tests.fixtures.build_fixtures import load_spec

    spec = load_spec(sys.argv[1])
    ms, issues = review_spec(spec, "planted" in sys.argv)
    print("language", ms.language, "| sections", [s.kind for s in ms.sections], "| conf", ms.structure_confidence)
    print("citations", len(ms.citations), "refs", len(ms.references), "style", ms.citation_style_detected)
    print("words", ms.word_counts)
    for i in issues:
        print(f"{i.rule_code:40} {i.certainty.value:9} {i.params} | {i.location.quote}")
