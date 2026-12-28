"""Save live Crossref and OpenAlex answers for the references in the synthetic manuscripts (run once, by hand).

    .venv/bin/python -m tests.fixtures.refs.capture --user-agent "<system name> (mailto:<contact email>)"

Each answer is stored unedited inside a small wrapper: {"request": {...}, "status": ..., "body": ...}.
Requests go out one per second. Only reference metadata is sent (author, year, title, source, DOI).
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

from app.checks.refs.lookup import (
    CROSSREF,
    OA_SELECT,
    OPENALEX,
    crossref_doi_url,
    crossref_query_params,
    openalex_doi_url,
    openalex_title_params,
)
from app.parsing.references import parse_reference

HERE = Path(__file__).parent

EXTRA = [
    # retracted (Retraction Watch record in Crossref's updated-by)
    "Wakefield, A. J., Murch, S. H., Anthony, A., et al. (1998). Ileal-lymphoid-nodular hyperplasia, non-specific "
    "colitis, and pervasive developmental disorder in children. The Lancet, 351(9103), 637–641. "
    "https://doi.org/10.1016/S0140-6736(97)11096-0",
    # an expression of concern, later a retraction (names and details as the Crossref record gives them)
    "Liu, J., Wang, H.-Z., & Sun, Y. (2018). Inhibition of CXCR4 by MicroRNA-1192 reduces the activation of Th17 "
    "cells and expression of inflammation factors in a mouse model of vulvovaginal candidiasis. Cellular Physiology "
    "and Biochemistry, 50(3), 893–910. https://doi.org/10.1159/000494475",
    # a DataCite DOI (arXiv): not in Crossref, found by OpenAlex
    "Vaswani, A., Shazeer, N., Parmar, N., et al. (2017). Attention is all you need. arXiv. "
    "https://doi.org/10.48550/arXiv.1706.03762",
    # a DOI that belongs to a different paper
    "Davis, F. D. (1989). Perceived usefulness, perceived ease of use, and user acceptance of information technology. "
    "MIS Quarterly, 13(3), 319–340. https://doi.org/10.2307/249009",
    # a DOI that does not exist
    "Rahim, N., & Tan, S. (2020). Cloud readiness of village enterprises. Journal of Rural Commerce, 4(1), 1–12. "
    "https://doi.org/10.9999/nonexistent.2020.001",
]


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] + "-" + hashlib.sha1(text.encode()).hexdigest()[:6]


def references() -> list[str]:
    out: list[str] = []
    for m in ("m1_quant_en", "m2_conceptual_en", "m3_quant_ms", "m4_slr_en"):
        mod = importlib.import_module(f"tests.fixtures.specs.{m}")
        out += list(mod.REFERENCES)
        for name in ("FAKE_REF", "FREY"):
            if hasattr(mod, name):
                out.append(getattr(mod, name))
    return list(dict.fromkeys(out + EXTRA))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user-agent", required=True)
    ap.add_argument("--sleep", type=float, default=1.0, help="seconds between requests")
    args = ap.parse_args()
    args_sleep = args.sleep
    client = httpx.Client(headers={"User-Agent": args.user_agent}, timeout=30, follow_redirects=True)
    saved = 0

    def get(kind: str, name: str, url: str, params: dict[str, str] | None = None) -> dict:
        nonlocal saved
        path = HERE / kind / f"{name}.json"
        if path.exists():
            return json.loads(path.read_text())
        time.sleep(args_sleep)
        r = client.get(url, params=params)
        try:
            body = r.json()
        except ValueError:
            body = r.text
        rec = {
            "request": {"url": url, "params": params or {}, "retrieved_at": datetime.now(UTC).isoformat(timespec="seconds")},
            "status": r.status_code,
            "body": body,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1))
        saved += 1
        print(r.status_code, kind, name)
        return rec

    for raw in references():
        e = parse_reference(raw, 0, 0)
        s = slug(raw)
        found_cr = False
        if e.doi:
            rec = get("crossref_work", s, crossref_doi_url(e.doi))
            found_cr = rec["status"] == 200
            if not found_cr:
                get("openalex_work", s, openalex_doi_url(e.doi), {"select": OA_SELECT})
        get("crossref_query", s, CROSSREF, crossref_query_params(e))
        oa = openalex_title_params(e)
        if oa and (not e.doi or not found_cr):
            get("openalex_search", s, OPENALEX, oa)
    print("saved", saved)


if __name__ == "__main__":
    main()
