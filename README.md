# Manuscript Readiness Checker (working name)

A web system that reviews an unpublished journal manuscript before the author submits it. The author picks one or more target journals and gets a separate Readiness Report for each one.

**Status: Phase 2 of 7.**
- Phase 1: rule-based checks A1 to A14, manual journal profiles, scoring for the rule-based categories, a report page and JSON export. See [docs/phase-1.md](docs/phase-1.md).
- Phase 2: the Journal Connector. Journal search by title or ISSN, guideline retrieval from DOAJ, publisher adapters and a crawler, a manual route for sites that block automated access, requirement extraction with source sentence and confidence, indexing and legitimacy checks, change tracking, and a comparison table across journals. See [docs/phase-2.md](docs/phase-2.md).

Reference verification, AI review, Word exports, sign-in and production deployment come in later phases.

This system is not a plagiarism checker and not an AI-text detector. Similarity checking requires iThenticate or Turnitin.

## Requirements

- Python 3.11 or later (tested on 3.11 and 3.13)
- Node.js 22 or later (for the web interface)
- Optional: PostgreSQL 16 and Redis 7, or Docker to run them. Without them the system uses SQLite and runs reviews inside the API process.

## Quick start (SQLite, no Redis)

```bash
make setup
```

```bash
make key
```

Paste the printed key into `backend/.env` as `ENCRYPTION_KEY=...`. Keep a copy somewhere safe: stored manuscripts cannot be opened without it.

```bash
make migrate
```

Then start the API and the web interface in two terminals:

```bash
make api
```

```bash
make web
```

Open http://localhost:3000. Add a journal under **Journal profiles** (search for it, or enter it by hand), then start a **New review**. The synthetic test manuscripts in `backend/tests/fixtures/generated/` (created by `make fixtures`) are a good first upload.

## Journal Connector settings

The connector reads public journal pages and asks the AI to pick out the requirements. In `backend/.env`:

- `CONTACT_EMAIL` (required for the connector) and `USER_AGENT_NAME`. Every request to journal sites, Crossref, OpenAlex and DOAJ names the system and gives this address. Without it the connector does not run, and journals can still be entered by hand.
- `ANTHROPIC_API_KEY` and `AI_MODEL` for requirement extraction. Without them, pages are still fetched and listed, and the user confirms values by hand.
- Optional: `ELSEVIER_API_KEY` for Scopus coverage and metrics (check the university's licence terms first), `OPENALEX_API_KEY`.

For pages that need JavaScript, install the headless browser once:

```bash
make browser
```

Indexing list files (SCImago, Web of Science Master Journal List, Scopus discontinued titles, Retraction Watch hijacked journals) are loaded from the command line until the admin page arrives in Phase 6:

```bash
cd backend && .venv/bin/python -m app.cli load-index-file sjr /path/to/scimagojr.csv --file-date 2026-12-01
```

Other commands:

```bash
make check-adapters
```

tries each publisher adapter on its example journal on the live web and reports which still work. Needs `CONTACT_EMAIL`.

```bash
make refresh-profiles
```

refreshes connected profiles older than `PROFILE_REFRESH_DAYS`. With Celery, `make beat` runs this daily and the shared-profile refresh monthly; without Celery, run it from cron.

## Offline demo

```bash
make demo
```

starts the API on port 8000 with saved copies of journal pages and a rule-based stand-in for the AI. Nothing is sent over the network. Start `make web` in a second terminal. Use it to try the screens, not for real reviews.

## With PostgreSQL and a background worker

```bash
make services-up
```

In `backend/.env` set:

```
DATABASE_URL=postgresql+psycopg://readiness:readiness@localhost:5432/readiness
JOB_BACKEND=celery
REDIS_URL=redis://localhost:6379/0
```

Then run `make migrate`, `make api`, `make worker`, `make beat` (scheduled jobs) and `make web`.

## Tests

```bash
make test
```

The run writes `backend/tests/reports/detection_summary.md`, which lists every planted error in the four synthetic manuscripts and whether it was caught. The connector tests use saved pages and API answers (see `backend/tests/fixtures/connector/SOURCES.md`) and never call live websites. `make lint` runs the Python linter and the TypeScript type check.

## Layout

```
backend/
  app/api          routes
  app/core         settings, encryption, storage, upload validation, i18n loader, config loader
  app/i18n         message catalogues (en.json, ms.json) for issues and reports
  app/parsing      .docx reading, structure detection, citations, basic reference parsing
  app/analysis     reference statistics and the journal compliance table
  app/checks       check interface, registry, rules/a01 ... a14
  app/connectors   journal search, Crossref/OpenAlex/DOAJ/Scopus clients, publisher adapters, crawler,
                   page fetching and cache, requirement extraction, indexing lists, refresh jobs, check-adapters
  app/ai           AI provider interface; Claude implementation, OpenAI and Gemini stubs
  app/scoring      Readiness Score
  app/reports      report builder, multi-journal comparison, copy with metadata removed
  app/models       Pydantic and SQLAlchemy models
  app/workers      review pipeline, Celery tasks, retention purge
  config/          YAML: headings, phrase lists, declarations, scoring, thresholds, publishers,
                   connector limits, indexing list columns, publisher templates, comparison effort
  prompts/         AI prompt templates, one versioned file each (requirement_extraction/v1.md)
  alembic/         database migrations
  tests/           pytest suite, fixture builder, journal profiles, detection report
frontend/          Next.js (TypeScript, Tailwind) web interface
  messages/        UI text per language, plus locales.json
docker/            development services (PostgreSQL, Redis)
docs/              phase notes and screenshots
```

Two folders differ from the suggested layout. `app/analysis` holds the reference statistics and the compliance table, which both the checks and the report builder use, so neither owns them. `app/i18n` holds the message catalogues apart from the loader code in `app/core`, so a translator edits text files only.

## Configuration

Word lists, heading dictionaries, declaration names, score weights and thresholds are YAML files in `backend/config/`. They are read at the start of each run, and each run records a hash of the configuration it used. A settings page for the Master Admin comes in Phase 6. Until then, edit the files directly.

## Adding a UI language

1. Copy `frontend/messages/en.json` to a new file, for example `zh.json`, and translate the values.
2. Add a line for it in `frontend/messages/locales.json`.
3. For report text, copy `backend/app/i18n/en.json` to the same language code and translate it.

No code changes are needed. A test checks that every language file has the same keys as English.

## Confidentiality

Uploaded manuscripts, parsed text, issue quotes and file names are encrypted at rest (AES-256-GCM). Manuscripts are deleted automatically after `RETENTION_DAYS` (default 30), and **My manuscripts** has a **Delete now** button for each one. In Phases 1 and 2 no manuscript text leaves the server. Phase 2 sends only the text of public journal guideline pages to the AI provider.
