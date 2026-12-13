"""Loads the editable YAML files in /config and fingerprints them for each run."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml

from app.core.config import get_settings

CONFIG_FILES = [
    "headings.yaml",
    "declarations.yaml",
    "stock_phrases.en.yaml",
    "stock_phrases.ms.yaml",
    "spelling_variants.yaml",
    "bm_english_terms.yaml",
    "acronyms_allowlist.yaml",
    "self_identifying.yaml",
    "thresholds.yaml",
    "scoring.yaml",
    "requirements.yaml",
    "article_types.yaml",
    "connector.yaml",
    "publishers.yaml",
    "publisher_templates.yaml",
    "indexing_lists.yaml",
    "comparison.yaml",
    "references.yaml",
    "ai_review.yaml",
    "rubrics.yaml",
    "method_checklists.yaml",
    "checklist.yaml",
    "exports.yaml",
    "versions.yaml",
]


class ConfigBundle(dict):  # type: ignore[type-arg]
    """All YAML config files keyed by file stem (e.g. 'scoring', 'stock_phrases.en')."""

    config_hash: str = ""

    def get_path(self, dotted: str, default: Any = None) -> Any:
        """Read a nested value: bundle.get_path('thresholds.em_dash_per_1000_words')."""
        stem, _, rest = dotted.partition(":")
        node: Any = self.get(stem)
        for part in rest.split(".") if rest else []:
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return default if node is None else node


def load_config(config_dir: Path | None = None) -> ConfigBundle:
    """Load every config file. Missing files raise, because checks depend on them."""
    directory = config_dir or get_settings().config_dir
    bundle = ConfigBundle()
    digest = hashlib.sha256()
    for name in CONFIG_FILES:
        path = directory / name
        raw = path.read_bytes()
        digest.update(name.encode() + b"\0" + raw)
        bundle[name.removesuffix(".yaml")] = yaml.safe_load(raw) or {}
    bundle.config_hash = digest.hexdigest()[:16]
    return bundle
