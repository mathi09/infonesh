# Phase 1 notes

Date: 10 December 2026. Scope from the master prompt: project scaffold; .docx parsing; structure detection; Journal Profile model with manual entry; rule modules A1 to A14; scoring for rule-based categories; a simple report page; JSON export; tests for every rule module.

## What works

**Upload and parsing**
- .docx upload with checks on type and size. .docm, .dotm, macro-bearing files, renamed files and files over the size limit are refused, with messages in English and Bahasa Melayu.
- Paragraph indices are kept, so every issue points back to a paragraph and character position for the Word comments in Phase 5.
- Language detection (English or Bahasa Melayu) sets the default report language.
- Structure detection uses Word heading styles first, then heading text from `config/headings.yaml` in both languages. The user can relabel a heading before the run if the system got it wrong.

**Journal profiles**
- Manual entry and editing of every field in Section 6 of the master prompt. Every edit is stored as a new version.
- A run stores the exact profile version it used, so an old report can always be reproduced.
- Values that are not entered show "Not provided". The checks never fill in a default limit.
- Each value records how it was obtained and its confidence level. A Medium or Low value produces "Check" findings, never "Fail", as Section 6.4 requires. In Phase 1 every value is entered by hand, so this matters more from Phase 2.

**Rule modules A1 to A14**: all fourteen run through one interface, `run(manuscript, profile, settings) -> list[Issue]`. Every finding is tagged "Rule", carries a quote of 30 words or fewer, and has a problem, why it matters and a suggested fix in both languages.

**Report**
- One report per selected journal, up to five journals per run.
- Overall score and category scores, with an on-screen explanation stating that the score is a heuristic and not an acceptance probability.
- "Fix before submitting" panel for Critical items.
- Compliance table: pass, check, fail or not provided for each journal requirement.
- Issue list with filters by severity, module and section. Each issue can be ignored with a reason, marked fixed or reopened, and the score updates.
- Reference statistics (A7), which give figures only and set no pass mark, as agreed.
- JSON export.
- Download of a copy with the author, last-modified-by and company properties removed.
- The UI and the report language can be switched between English and Bahasa Melayu independently.

**Confidentiality**
- Manuscripts, parsed text, issue quotes and file names are encrypted with AES-256-GCM.
- Automatic deletion after 30 days, plus a Delete now button. Usage records keep metadata only.
- In Phase 1 no manuscript text leaves the server, and the notice before each run says so.

**Optional overlap check (A14)**: the user can upload earlier papers of their own. The report labels any matches "Overlap with your uploaded papers", never plagiarism.

## Test results

| Check | Result |
|---|---|
| pytest (Python 3.13 and 3.11) | 349 passed |
| Planted errors caught by Phase 1 rule modules | 44 of 44 (100%) |
| Issues raised on the four clean manuscripts | 0 on each |
| Linter (ruff) and TypeScript type check | clean |
| Production build of the web interface | succeeds (11 routes) |
| Database migration on SQLite and PostgreSQL 16 | applies; models and migration match |
| One review through PostgreSQL, Redis and a Celery worker | completed; same scores as SQLite (72.6 and 63) |
| Browser walkthrough (screenshots below) | no browser errors |

The full table, by error type, by module and per planted error, is in `backend/tests/reports/detection_summary.md`. Each planted error is tested on its own against the clean manuscript, and all errors are also tested together.

Two planted errors are not counted as Phase 1 detections:

- **"A reference that does not exist"** (m1-p11) needs Crossref and OpenAlex lookups, which come in Phase 3. The rule checks only see that the reference has no DOI.
- **"A hypothesis without supporting argument"** (m1-p08) is counted, but only in part. The rule check finds a hypothesis label that is never developed in the literature review. Whether an argument is *adequate* is a judgement for AI module C4 in Phase 4.

The four synthetic manuscripts are an English PLS-SEM paper on AI adoption by Malaysian MSMEs, an English conceptual paper, a Bahasa Melayu quantitative paper and an English systematic review. All names, institutions, journals and references in them are invented.

## Screenshots

In `docs/phase-1/screenshots/`:

1. `01-new-review.png`: upload, detected sections, two journals, options, notice
2. `02-report-top.png`: Fix before submitting, journal panel, score
3. `03-report-full.png`: the whole report
4. `04-issues-filtered.png`: issue list filtered to Critical
5. `05-report-journal-b.png`: the second journal's report
6. `06-report-bm.png`: interface and report in Bahasa Melayu
7. `07-dashboard.png`: My manuscripts
8. `08-profile-form.png`: journal profile entry
9. `09-not-available.png`: a later-phase page showing "Not available yet"

## Not done in Phase 1 (by design)

- Journal search, the journal connector, indexing checks and requirement extraction (Phase 2).
- Reference verification against Crossref and OpenAlex, retraction checks and charts (Phase 3). Phase 1 parses references with rules only.
- AI modules C1 to C13, Golden Thread matrix and journal fit (Phase 4). Their categories show "Not available yet" and are left out of the overall score. The Methodology and Analysis category is shown, but it is not yet in the overall score, because Phase 1 covers only its numeric-consistency part.
- Annotated .docx, .docx and .pdf reports, version comparison screen and pre-submission checklist (Phase 5). Uploading a revised version already works, and the API keeps the versions linked.
- Sign-in, roles, Master Admin pages, quotas and production deployment (Phase 6). Phase 1 uses one development user, and the API refuses that user when `APP_ENV=production`.
- PDF input (Phase 3, as agreed).

## Please review before Phase 2

1. **Bahasa Melayu text.** I drafted all Bahasa Melayu UI text, issue messages, the BM heading dictionary and the BM stock-phrase list. A native speaker should read `frontend/messages/ms.json`, `backend/app/i18n/ms.json`, `backend/config/headings.yaml` and `backend/config/stock_phrases.ms.yaml`.
2. **Word lists.** The stock-phrase lists (36 English and 18 BM lines), the US/UK spelling pairs and the list of English terms that should be italicised in BM text are starting lists. Add or remove entries to suit your field.
3. **Score weights and deductions** in `backend/config/scoring.yaml`: Critical 25, Major 10, Minor 3, with each rule counted at most three times per category. These follow the table you accepted. Adjust them after you have seen a few real reports.
4. **Thresholds** in `backend/config/thresholds.yaml`. For example, heavy em dash use starts at 2 per 1,000 words, and the duplicate-sentence check needs 95% similarity on sentences of eight words or more. These are build defaults, not journal rules.

## Known limitations

- Structure detection is reliable when the manuscript uses Word heading styles or conventional heading text. Unusual headings (for example "Setting the scene" for the introduction) are reported as low confidence, and the user is asked to relabel them.
- Rule-based reference parsing handles APA 7, Harvard and numbered styles. Unusual formats can be parsed wrongly, and the citation cross-check can then report a false mismatch. Phase 3 adds an AI fallback for parsing.
- The numeric-consistency check (A10) reads sample size, response rate, number of hypotheses and R² from common phrasings in both languages ("n = 384", "384 respondents", "a response rate of 72%", "six hypotheses", "H1 to H6"). It will miss figures stated in other forms.
- The blind-review check (A13) finds author names only if the author types them in when starting a review. It also finds emails, ORCID iDs, grant numbers and self-identifying phrases from the editable list.
- The Celery worker was tested with a local Redis and PostgreSQL, not with the Docker services, because Docker was not running in the build environment. `docker/docker-compose.dev.yml` uses the same versions (PostgreSQL 16, Redis 7).
