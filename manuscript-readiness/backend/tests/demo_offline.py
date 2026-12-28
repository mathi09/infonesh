"""Offline demo server: the real API, with journal websites and the AI provider replaced by test stand-ins.

For screenshots and walkthroughs without touching live websites or an AI service:

    JOB_BACKEND=thread .venv/bin/python -m tests.demo_offline --db /tmp/demo.db --storage /tmp/demo-storage

Every page the connector "fetches" is a saved copy from tests/fixtures/connector (see SOURCES.md there), and every
Crossref and OpenAlex answer is a saved copy from tests/fixtures/refs. The AI answers come from simple rules that copy
sentences from those pages; the content review answers come from tests/ai_fakes.py, which copies sentences from the
manuscript. Nothing is sent over the network. The contact email is a reserved example.org address and
never leaves the process. Do not use this for real reviews.
"""

from __future__ import annotations

import argparse
import os
import re
from typing import Any

DEMO_CONTACT = "demo-offline@example.org"

_SENTENCE = re.compile(r"[^.\n]*\.")


def _pages(user: str) -> list[tuple[int, str, str]]:
    blocks = re.split(r"\n\n---\n\n", user)
    out = []
    for b in blocks:
        m = re.search(r"\[Page (\d+)\] URL: ([^\n]+)\n(.*)", b, re.DOTALL)  # pasted text has a label, not a URL
        if m:
            out.append((int(m.group(1)), m.group(2), m.group(3)))
    return out


def demo_answer(user: str) -> dict[str, Any]:
    """Rule-based stand-in for the model: finds a few common requirement sentences and quotes them verbatim."""
    values: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(field: str, value: str, sentence: str, page: int, conf: str) -> None:
        if field not in seen:
            seen.add(field)
            values.append(
                {
                    "field": field,
                    "value": value,
                    "source_sentence": sentence.strip(),
                    "page_number": page,
                    "confidence": conf,
                    "confidence_reason": "demo rule",
                }
            )

    for page, _url, text in _pages(user):
        for s in _SENTENCE.findall(text):
            low = s.lower()
            m = re.search(r"(?:no longer than|not exceed|maximum of|up to|between [\d,]+ and) ([\d,]{4,}) words", low)
            if m and "abstract" not in low:
                add("word_limit.max", m.group(1).replace(",", ""), s, page, "Medium")
                if "including references" in low or "inclusive of references" in low:
                    add("word_limit.counts_references", "true", s, page, "High")
            m = re.search(r"abstract[^.]*?(?:of|to|maximum of|not exceed|no more than) (?:\d+ to )?(\d{2,3}) words", low)
            if m:
                add("abstract.max_words", m.group(1), s, page, "High")
            m = re.search(r"between ([\d,]{4,}) and [\d,]{4,} words", low)
            if m and "abstract" not in low:
                add("word_limit.min", m.group(1).replace(",", ""), s, page, "Medium")
            m = re.search(r"(\d) to (\d) keywords", low)
            if m:
                add("keywords.min", m.group(1), s, page, "High")
                add("keywords.max", m.group(2), s, page, "High")
            m = re.search(r"up to (\d+) keywords", low)
            if m:
                add("keywords.max", m.group(1), s, page, "High")
            if "data availability statement" in low and ("must" in low or "should" in low):
                add("required_declarations", "data_availability", s, page, "High")
            if "double-blind" in low or "double blind" in low:
                add("peer_review_type", "double-blind", s, page, "Medium")
    return {"values": values}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", required=True, help="SQLite file for the demo (created if missing)")
    ap.add_argument("--storage", required=True, help="Folder for encrypted demo uploads")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    os.environ["DATABASE_URL"] = f"sqlite:///{args.db}"
    os.environ["STORAGE_DIR"] = args.storage
    os.environ["CONTACT_EMAIL"] = DEMO_CONTACT
    os.environ.setdefault("JOB_BACKEND", "thread")
    # The demo is local and offline: sign in as the development user, no account needed.
    os.environ["DEV_USER_LOGIN"] = "true"
    os.environ["APP_ENV"] = "development"
    os.environ["AI_PROVIDER"] = "none"  # the real provider is never called; the stand-in below answers

    import uvicorn

    import app.models.orm  # noqa: F401  (registers the tables)
    from app.core.config import get_settings
    from app.core.yaml_config import load_config
    from app.main import create_app
    from app.models.db import Base, get_engine
    from tests.connector_fakes import FakeProvider, make_client, standard_web

    get_settings.cache_clear()
    settings = get_settings()
    settings.render_js_pages = False
    config = load_config()
    web = standard_web()
    provider = FakeProvider(demo_answer)

    def client_factory(*_a: Any, **_k: Any):  # type: ignore[no-untyped-def]
        return make_client(web, config, settings)

    import app.api.journals as journals_api
    import app.connectors.service as service

    service.PoliteClient = client_factory  # type: ignore[assignment,misc]
    journals_api.PoliteClient = client_factory  # type: ignore[assignment,misc]
    service.get_provider = lambda _s: provider  # type: ignore[assignment]

    import app.workers.reference_stage as reference_stage
    from tests.refs_fakes import FakeBibliographicWeb, make_refs_client

    refs_web = FakeBibliographicWeb()  # saved Crossref and OpenAlex answers (tests/fixtures/refs)
    reference_stage.PoliteClient = lambda config=None, **_k: make_refs_client(refs_web, config or load_config())  # type: ignore[assignment,misc]
    # The content review (C1 to C13) and the A1 heading fallback use the scripted stand-in from tests/ai_fakes.py.
    import app.api.meta as meta_api
    import app.workers.ai_stage as ai_stage
    import app.workers.structure_stage as structure_stage
    from tests.ai_fakes import FakeAIProvider

    review_ai = FakeAIProvider(name="demo", model="scripted stand-in (offline demo)",
                               label="Offline demo finding (not a real review)")  # fmt: skip
    ai_stage.get_provider = lambda: review_ai  # type: ignore[assignment]
    structure_stage.get_provider = lambda: review_ai  # type: ignore[assignment]
    meta_api.ai_status = lambda _s=None: {  # type: ignore[assignment]
        "available": True,
        "provider": "demo",
        "model": "scripted stand-in (offline demo)",
        "reason": None,
    }
    journals_api.ai_status = lambda _s=None: {  # type: ignore[assignment]
        "available": True,
        "provider": "demo",
        "model": "rule-based stand-in (offline demo)",
        "reason": None,
    }
    Base.metadata.create_all(get_engine())
    uvicorn.run(create_app(), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
