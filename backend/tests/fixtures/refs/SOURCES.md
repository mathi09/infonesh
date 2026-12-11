# Saved Crossref and OpenAlex answers

These are real answers from the public Crossref REST API (`api.crossref.org`) and the OpenAlex API
(`api.openalex.org`), saved on 11 December 2026 by `capture.py`. Tests replay them, so no test calls the live APIs.

- Each file holds the request (URL, parameters, retrieval time), the HTTP status and the unedited answer body.
- Only reference metadata was sent: author, year, title, source and DOI from the synthetic manuscripts' reference
  lists, plus a few real retracted or corrected works added in `capture.py` to test the retraction check.
- The capture used the User-Agent `readiness-dev-check (development research)` with no contact email, because the
  system's contact email was not decided yet. Crossref answered with 429 to bursts sent this way; the live system
  must send its real contact email (`CONTACT_EMAIL`) as both APIs ask.

Crossref metadata is free to reuse (Crossref states its metadata has no copyright restrictions). OpenAlex data is
released under CC0. ⚠ VERIFY both statements on the providers' current pages before publishing this repository.
