# Manuscript Readiness Checker (working name)

A web system that reviews an unpublished journal manuscript before the author submits it. The author picks one or more target journals and gets a separate Readiness Report for each one.

**Status: all seven phases are built.**
- Phase 1: rule-based checks A1 to A14, manual journal profiles, scoring for the rule-based categories, a report page and JSON export. See [docs/phase-1.md](docs/phase-1.md).
- Phase 2: the Journal Connector. Journal search by title or ISSN, guideline retrieval from DOAJ, publisher adapters and a crawler, a manual route for sites that block automated access, requirement extraction with source sentence and confidence, indexing and legitimacy checks, change tracking, and a comparison table across journals. See [docs/phase-2.md](docs/phase-2.md).
- Phase 3: reference verification. Reference parsing, lookups in Crossref and OpenAlex with a local cache, the retraction check, reference statistics with charts, and basic PDF input. See [docs/phase-3.md](docs/phase-3.md).
- Phase 4: AI review. Modules C1 to C13 with quote verification, the Golden Thread alignment matrix, journal fit in the comparison, simulated peer review, token and cost logging, and monthly AI limits per user. See [docs/phase-4.md](docs/phase-4.md).
- Phase 5: exports and revisions. The manuscript with Word comments at each issue, the report as .docx and .pdf, version comparison (Fixed, Still open, New) and the pre-submission checklist. See [docs/phase-5.md](docs/phase-5.md).
- Phase 6: accounts and administration. Sign-up with email verification, password reset, sessions, the User and Master Admin roles, rate limits, the Master Admin pages (users, usage and costs, profile library, indexing lists, settings and API keys, configuration editor, audit log), monthly AI limits, emails for guideline changes, the full English and Bahasa Melayu interface, and the Docker Compose production stack with nginx and HTTPS. See [docs/phase-6.md](docs/phase-6.md) and, for a server, [docs/deployment.md](docs/deployment.md).
- Phase 7: LaTeX input (a .tex file or a project .zip, for example from Overleaf), page numbers on issues in PDF manuscripts with an annotated PDF copy and a cleaned PDF copy, draft interface translations in Mandarin, Tamil and Arabic (right to left), and batch review for supervisors with a side-by-side comparison and an Excel download. See [docs/phase-7.md](docs/phase-7.md).

This system is not a plagiarism checker and not an AI-text detector. Similarity checking requires iThenticate or Turnitin.

## Requirements

- Python 3.11 or later (tested on 3.11 and 3.13)
- Node.js 22 or later (for the web interface)
- Optional: PostgreSQL 16 and Redis 7, or Docker to run them. Without them the system uses SQLite and runs reviews inside the API process.

## Quick start (SQLite, no Redis)

The system sits in the `manuscript-readiness` folder of the repository. Run every command in this guide from that folder, not from the repository root.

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

Create your own Master Admin account (it asks for a password):

```bash
make admin EMAIL=you@example.org
```

Then start the API and the web interface in two terminals:

```bash
make api
```

```bash
make web
```

Open http://localhost:3000 and sign in. Add a journal under **Journal profiles** (search for it, or enter it by hand), then start a **New review** with a .docx, .pdf, .tex or LaTeX project .zip file. The synthetic test manuscripts in `backend/tests/fixtures/generated/` (created by `make fixtures`) are a good first upload. To review several manuscripts against the same journals, use **Batch review**.

## Journal Connector settings

The connector reads public journal pages and asks the AI to pick out the requirements. In `backend/.env`:

- `CONTACT_EMAIL` (required for the connector) and `USER_AGENT_NAME`. Every request to journal sites, Crossref, OpenAlex and DOAJ names the system and gives this address. Without it the connector does not run, and journals can still be entered by hand.
- `ANTHROPIC_API_KEY` and `AI_MODEL` for requirement extraction. Without them, pages are still fetched and listed, and the user confirms values by hand.
- Optional: `ELSEVIER_API_KEY` for Scopus coverage and metrics (check the university's licence terms first), `OPENALEX_API_KEY`.

For pages that need JavaScript, install the headless browser once:

```bash
make browser
```

Web of Science coverage comes from the Clarivate Web of Science Journals API when a Clarivate key is set (it needs a paid licence), and otherwise from the Master Journal List file. Indexing list files (SCImago, Web of Science Master Journal List, Scopus discontinued titles, Retraction Watch hijacked journals) are uploaded on the Admin page (**Indexing lists**), or loaded from the command line:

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

## Reference verification settings

Each reference is looked up in Crossref, then OpenAlex. In `backend/.env`:

- `CONTACT_EMAIL` is needed here too. Without it no lookup is made and the report shows "Not checked" for every reference.
- `OPENALEX_API_KEY` (optional, free). Without a key OpenAlex allows only a small number of requests a day from one address.
- `ANTHROPIC_API_KEY` (optional). Reference entries that the rules cannot read well are sent to the AI. Only those entries are sent.
- `MAX_PDF_PAGES` (default 300) limits the size of PDF uploads.
- `GROBID_URL` (optional) points to a GROBID service, used only for PDF uploads. To start one:

```bash
docker compose -f docker/docker-compose.dev.yml --profile grobid up -d
```

Then set `GROBID_URL=http://localhost:8070`.

Thresholds, cache days and the retraction notice types are in `backend/config/references.yaml`.

## AI review settings

In `backend/.env`:

- `AI_PROVIDER` (`anthropic`; `openai` and `gemini` are stubs that report "Not available yet"), `AI_MODEL` and `ANTHROPIC_API_KEY`.
- `AI_MAX_TOKENS`, `AI_TIMEOUT_SECONDS` and `AI_EFFORT`. `AI_TEMPERATURE` is kept for providers that accept it. Current Claude models do not accept it, so it is not sent to them.
- `AI_FALLBACKS=default` lets Anthropic retry a declined request on another model. Leave it empty to switch this off.
- `AI_PRICE_INPUT_PER_MTOK_USD`, `AI_PRICE_OUTPUT_PER_MTOK_USD` and the two cache prices. Without them, token counts are logged but the cost shows as not available, and monthly limits cannot be measured.

Without a key the review still runs: rule checks and reference checks are reported, and the AI modules show "Not checked". Quote matching, severity and text limits are in `backend/config/ai_review.yaml`; rubrics in `rubrics.yaml`; method checklists in `method_checklists.yaml`.

## Accounts and sign-in

- **Sign-up:** anyone who can reach the site can create an account. The account must confirm its email address before it can sign in (`REQUIRE_EMAIL_VERIFICATION`).
- **Email:** set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD` and `MAIL_FROM` in `backend/.env`. Without a mail server, each email is saved as an .eml file in `backend/storage/outbox/`, so you can open the verification or reset link by hand during development.
- **Passwords:** at least `PASSWORD_MIN_LENGTH` characters (default 10), stored as Argon2id hashes. Sign-in lasts `SESSION_DAYS` (default 14). A password reset or change signs the account out everywhere else.
- **Roles:** User (own manuscripts, runs and reports only) and Master Admin. `make admin EMAIL=...` creates the first Master Admin or promotes an existing account; after that, roles are changed on the Admin page.
- **Rate limits:** sign-in, sign-up, emails, uploads and review runs are limited per address or per user (`RATE_LIMIT_*`). Use `RATE_LIMIT_BACKEND=redis` when more than one API process runs.
- **Development shortcut:** `DEV_USER_LOGIN=true` signs everyone in as one local user without a password. The server refuses to start with it when `APP_ENV=production`. `make demo` uses it.

## Master Admin pages

The Admin page has eight tabs: Overview, Users (role, enable or disable, monthly AI limit, send a reset link), Usage and costs, Profile library (shared profiles, refresh all), Indexing lists (upload and switch off), Settings and keys, Configuration (edit the YAML files, with a history of earlier versions) and Audit log. The admin sees usage metadata (user, date, word count, cost), never manuscript content.

**Settings and keys** stores the contact email, retention days, journal limits, the AI provider, model, effort and prices, and the API keys for Anthropic, Elsevier, Clarivate and OpenAlex. A value saved there takes priority over `backend/.env` and reaches the API and the worker within about 30 seconds. Keys are stored encrypted and are never shown again; **Clear** returns to the `backend/.env` value.

## Production deployment

`docker/docker-compose.yml` runs nginx (HTTPS with Let's Encrypt), the web interface, the API, the Celery worker and scheduler, PostgreSQL and Redis, with GROBID as an option. [docs/deployment.md](docs/deployment.md) walks through a VPS install step by step, with backups, restore and upgrades.

## Report exports

- **What you can download:** each journal tab of a finished review has the report as .docx and as .pdf, and a copy of the manuscript with a note at each issue: Word comments for a .docx upload, highlights and notes for a .pdf upload. A LaTeX upload has no annotated copy. The manuscript must not have been deleted yet.
- **Settings:** `backend/config/exports.yaml` sets which issues get a comment, the comment author name and the PDF fonts.
- **PDF fonts:** the PDF uses DejaVu Sans so that Malay text and symbols print correctly. On Debian or Ubuntu, install `fonts-dejavu-core`, or point `PDF_FONT_DIR` to a folder with `DejaVuSans.ttf`, `DejaVuSans-Bold.ttf` and `DejaVuSans-Oblique.ttf`. Without them the PDF uses Helvetica and replaces symbols it cannot print.

## Offline demo

```bash
make demo
```

starts the API on port 8000 with saved copies of journal pages, saved Crossref and OpenAlex answers, and a scripted stand-in for the AI (its findings are placeholders, not a real review). Nothing is sent over the network. Start `make web` in a second terminal. Use it to try the screens, not for real reviews.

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

The run writes `backend/tests/reports/detection_summary.md`, which lists every planted error in the four synthetic manuscripts and whether it was caught. The connector and reference tests use saved pages and API answers (see `SOURCES.md` in `backend/tests/fixtures/connector/` and `backend/tests/fixtures/refs/`) and never call live websites. `make lint` runs the Python linter and the TypeScript type check.

## Layout

```
backend/
  app/api          routes
  app/core         settings, encryption, storage, upload validation, i18n loader, config loader
  app/i18n         message catalogues (en.json, ms.json) for issues and reports
  app/parsing      .docx, .pdf and LaTeX reading, structure detection, citations, reference parsing (rules, AI, GROBID)
  app/analysis     reference statistics and the journal compliance table
  app/checks       check interface, registry, rules/a01 ... a14, refs/ (Crossref and OpenAlex lookup, B2, B3)
  app/connectors   journal search, Crossref/OpenAlex/DOAJ/Scopus clients, publisher adapters, crawler,
                   page fetching and cache, requirement extraction, indexing lists, refresh jobs, check-adapters
  app/ai           AI provider interface; Claude implementation, OpenAI and Gemini stubs
  app/scoring      Readiness Score
  app/reports      report builder, multi-journal comparison, batch comparison, annotated and cleaned copies (.docx, .pdf)
  app/models       Pydantic and SQLAlchemy models
  app/workers      review pipeline, Celery tasks, retention purge
  config/          YAML: headings, phrase lists, declarations, scoring, thresholds, publishers,
                   connector limits, indexing list columns, publisher templates, comparison effort
  prompts/         AI prompt templates, one versioned folder per prompt (c01_title/v1.md ... c13_simulated_review/v1.md,
                   ai_common/v1.md, a01_structure/v1.md, requirement_extraction/v1.md, reference_parsing/v1.md)
  alembic/         database migrations
  tests/           pytest suite, fixture builder, journal profiles, detection report
frontend/          Next.js (TypeScript, Tailwind) web interface
  messages/        UI text per language (en, ms; zh, ta and ar as drafts), plus locales.json
docker/            development services (docker-compose.dev.yml) and the production stack
                   (docker-compose.yml, nginx/, backup.sh)
docs/              phase notes and screenshots
```

Two folders differ from the suggested layout. `app/analysis` holds the reference statistics and the compliance table, which both the checks and the report builder use, so neither owns them. `app/i18n` holds the message catalogues apart from the loader code in `app/core`, so a translator edits text files only.

## Configuration

Word lists, heading dictionaries, declaration names, score weights and thresholds are YAML files in `backend/config/`. They are read at the start of each run, and each run records a hash of the configuration it used. The Master Admin edits them on the Admin page (**Configuration**): a save is refused if the YAML is broken or the configuration no longer loads, and the previous version is kept in `config/.history/`. Editing the files directly also works.

## Adding a UI language

1. Copy `frontend/messages/en.json` to a new file, for example `zh.json`, and translate the values.
2. Add a line for it in `frontend/messages/locales.json`. Add `"dir": "rtl"` for a right-to-left script, and `"draft": true` until a native speaker has checked it (a footer then says so).
3. For report text, copy `backend/app/i18n/en.json` to the same language code and translate it.

No code changes are needed. A test checks that English and Bahasa Melayu have the same keys, and that a draft language covers every key outside the admin pages; missing text falls back to English.

The Mandarin, Tamil and Arabic interface files are drafts of this kind; reports in those languages are not built. A PDF report in a script the DejaVu fonts do not cover (⚠ VERIFY: Chinese and Tamil, as far as I know) needs another font in `PDF_FONT_DIR`. Checking manuscripts written in a new language also needs its heading dictionary, phrase list and rubric texts in `backend/config/`.

## Confidentiality

Uploaded manuscripts, parsed text, issue quotes and file names are encrypted at rest (AES-256-GCM). Manuscripts are deleted automatically after `RETENTION_DAYS` (default 30), and **My manuscripts** has a **Delete now** button for each one. What is sent:

- The AI provider receives the manuscript text (without the reference list) for the AI review, when a provider is set. The New Review page says so before each run.

- Crossref and OpenAlex receive only reference metadata (author, year, title, source, DOI).
- The AI provider receives the text of public journal guideline pages and, when the rules cannot read a reference entry well, that entry.
- GROBID, if configured, receives the reference entries from PDF uploads.

Reference results are stored encrypted with the run and are deleted with the manuscript.

The Master Admin pages show usage metadata only (user, date, word count, AI cost), never manuscript text, file names or issue quotes. Admin actions, sign-ins and failed sign-ins are recorded in the audit log. Backups of a production server hold encrypted copies of manuscripts until the backups themselves are deleted; [docs/deployment.md](docs/deployment.md) explains how to keep that within the retention period.

The report exports and the manuscript with Word comments are made when you download them and are not stored on the server. They contain quotes from the manuscript, so keep the downloaded files as confidential as the manuscript.
