# Phase 3: Reference verification

This phase adds:
- reference parsing;
- checks against Crossref and OpenAlex, with a local cache;
- the retraction check;
- reference statistics with charts;
- basic PDF input.

## What works

### Reference parsing (B1)

- Each entry in the reference list is read into these fields: authors, year, title, source, volume, issue, pages and DOI.
- Rules read author-date styles (APA 7, Harvard) and numbered styles (Vancouver, IEEE, Nature-style).
- **AI fallback.** An entry that the rules read with low confidence goes to the AI, if a provider is set. The threshold is 0.6, set in `config/references.yaml`.
  - Each value the AI returns must also appear in the entry itself (fuzzy score of at least 90). Any value that fails this is dropped, so the AI cannot add an author or a DOI that is not in the text.
  - Only the reference entries are sent, never the rest of the manuscript.
  - The prompt is `prompts/reference_parsing/v1.md`, and each entry records whether the rules, the AI or GROBID read it.
  - Without an AI provider, the rule result is kept.
- **GROBID (optional).** For PDF uploads, GROBID can run as a separate container (`GROBID_URL`). It is asked only about entries that the rules read poorly.

### Verification (B2, B4, B5, B6)

**How a reference is looked up**
- If the entry has a DOI, the system fetches that DOI's record from Crossref. If Crossref has no record, it tries OpenAlex.
- If there is no DOI, it searches Crossref with author, year, title and source, then searches OpenAlex.

**How a match is decided.** Three things are compared:
- title similarity;
- year (one year apart is allowed, to cover online and print dates);
- the first author's family name.

**Results.** Every finding is marked "Check", never "Fail", and carries the evidence type Database.

| Status shown | Meaning | Finding |
|---|---|---|
| Verified | Title, year and first author match a record | none |
| Minor mismatch | The same work, with small differences, listed field by field | `B2.minor_mismatch`, Minor |
| DOI missing | The work was found but the entry has no DOI. The DOI found is shown for the author to confirm. | `B2.doi_missing`, Minor |
| (any) with a DOI problem | The entry's DOI is not registered, or it belongs to a different work | `B2.doi_incorrect`, Major |
| Not found | Neither database has a matching record. The closest record is shown. | `B2.not_found`, Major, for journal articles; `B2.not_found_other`, Suggestion, for books, chapters, reports, theses and web pages |
| Not checked | No contact email is set, the API could not be reached, or the list is longer than `max_references` (300) | none |

The wording for a missing reference is always "Not found in Crossref or OpenAlex: please check this reference". The word "fabricated" is never used.

**Etiquette and cache**
- Every request carries a User-Agent with the system name and contact email.
- Crossref requests also carry `mailto`. OpenAlex requests carry the API key, if one is set.
- At most one request per second goes to each host.
- After a 429 or 5xx answer the request is retried with backoff, and a `Retry-After` header is obeyed.
- Answers are kept in the local cache table for 7 days (`cache_days`), so a repeated run sends no new queries. The nightly job deletes cache rows older than 30 days.
- Only reference metadata is sent: author, year, title, source and DOI. No manuscript text is sent.

### Retraction check (B3)

- **Crossref:** the `updated-by` field lists notices (retraction, partial retraction, withdrawal, removal, expression of concern, correction and others). Each notice names its source: `retraction-watch` or `publisher`.
- **OpenAlex:** a work with `is_retracted` set is also counted as retracted.
- **Findings:**
  - a retracted work gives `B3.retracted` (Major);
  - an expression of concern gives `B3.expression_of_concern` (Minor);
  - corrections are shown in the table for information and give no finding.
- **What the report shows:**
  - a red alert above the table, with a button that shows only those references;
  - a red chip next to the reference's own status;
  - each notice with its type, date, source and a link to the notice's DOI.

These lists of notice types are in `config/references.yaml`.

### Reference statistics (A07), now with charts

- **Tiles:**
  - total references;
  - the share from the last 5 and last 10 years, with "x of y with a year";
  - self-citations (from the author names entered);
  - references from the target journal (information only, not scored).
- **Year chart:** one column per year, from the oldest reference to the current year. Years more than 40 years back are grouped into one "Before" column. Brackets mark the last 5 and last 10 years.
- **Reference types:** shown as ranked bars (journal articles, books, web sources, preprints, other).
  - When Crossref or OpenAlex gives a clear type, that type is used.
  - Otherwise the type comes from how the entry is written.
  - The report says how many types came from each source.
- **Charts:**
  - Hovering over a bar, or moving along the bars with the arrow keys, shows the count.
  - Each chart has a table view for screen readers and printing.
  - The colour passed a colour-vision check, and the charts fit a phone screen.

### Verification table in the report

- **Filters:** all references, each status, or works with notices.
- **Each row:** the reference as written, the status, and where it was found.
- **Opening a row shows:**
  - the differences;
  - the DOI found;
  - the database record;
  - for a reference that was not found, the closest record.
- **Layout:** on a phone, each row becomes a card.
- **When verification did not run:** the panel says why. The possible reasons are:
  - no contact email;
  - "Delete now" was used;
  - retention removed the results.

### Run progress

The reference step shows "12 of 19" while it runs.

### PDF input (basic)

- **What is accepted:**
  - .pdf uploads are accepted and checked by content, not only by file name, so a Word file renamed to .pdf is refused;
  - the system reads text, headings, reference list and document properties with pdfplumber;
  - nothing in the file is run.
- **What is refused, each with a clear message:**
  - password-protected PDFs;
  - scanned PDFs without a text layer;
  - files over `MAX_PDF_PAGES` (300).
- All rule checks run on PDF text. Blind-review checks read the PDF's author and XMP properties.

### Confidentiality

- Reference results are stored encrypted with the run.
- "Delete now" and the retention job remove them along with the manuscript.

## Test results

| Check | Result |
|---|---|
| pytest, whole backend | 484 passed, 1 skipped (see below) |
| New Phase 3 tests: reference parsing and verification, PDF input, GROBID, report | 62 tests in four new files, plus additions to existing ones |
| Planted errors (rule checks A1 to A14, B2, B3) | 45 of 45 caught (100%) |
| Linter (ruff) and TypeScript type check | clean |
| Production build of the web interface | succeeds |
| UI text check, English and Bahasa Melayu | same keys and placeholders in both |
| Browser walkthrough on the offline demo, desktop and phone | no browser errors, no sideways scrolling |

The reference tests replay real Crossref and OpenAlex answers saved on 11 December 2026 (see `backend/tests/fixtures/refs/SOURCES.md`). No test calls the live APIs. Among other things they show that:
- a reference with a correct DOI is verified, and one with a wrong or unregistered DOI is flagged;
- a reference that does not exist gives "Not found in Crossref or OpenAlex: please check this reference" and never the word "fabricated";
- OpenAlex is tried when Crossref has no match;
- retracted works and expressions of concern are found from both Crossref and OpenAlex data;
- a second run uses the cache and sends no requests;
- without a contact email nothing is sent, and the report shows "Not checked";
- a 429 is retried after the time in `Retry-After`;
- the AI fallback drops any value not found in the entry, and if the AI call fails the rule result is kept;
- "Delete now" removes the reference results;
- a PDF gives the same rule findings as the Word version of the same manuscript.

**The skipped test** is the slot for planted errors in modules from later phases. There are none yet, so pytest reports it as skipped.

**The finding on the clean manuscript.** The clean version of m1 (PLS-SEM) has one finding: Hair et al. (2022), a book, is in neither database in the form cited. It is reported as a Suggestion (`B2.not_found_other`). Books are often missing from both databases, which is why this code is not Major.

## Screenshots

These come from the offline demo, which replays the saved Crossref and OpenAlex answers. For the demo only, the m1 manuscript had one real retracted paper added to its reference list, so the retraction alert could be shown. The test fixtures do not contain it.

In `docs/phase-3/screenshots/`:

1. `01-verification-table.png`: verification table with status counts and filters
2. `02-not-found-filter.png`: the "Not found" filter, with the closest record shown
3. `03-retraction-alert.png`: retraction alert and the notice details
4. `04-reference-statistics.png`: tiles, year chart and reference types
5. `05-chart-tooltip.png`: hovering over a year column
6. `06-phone-verification.png`: the verification table on a phone
7. `07-phone-statistics.png`: the statistics on a phone

## Not done in Phase 3

- **No live run yet.** Crossref and OpenAlex need `CONTACT_EMAIL`, which is not set here. The saved answers were captured without it.
- **GROBID was not run live.** There is no Docker in this environment. The GROBID client is tested against saved GROBID answers.
- **PDF is basic.** The prompt lists PDF improvements for Phase 7. The current limits:
  - no OCR;
  - no cleaned copy for PDF (the cleaned copy in A13 is for .docx only);
  - footnotes, sidebars and text boxes are not rebuilt in reading order;
  - PDFs made by LibreOffice do not store "company" or "last modified by", so those two blind-review checks have nothing to read in such files.
- **Self-citation** still uses the author names typed in for each review. Matching by ORCID is not built.
- Everything listed for Phases 4 to 6 in the master prompt.

## Please check before Phase 4

1. **Contact email and system name.** These are still open. Reference verification shows "Not checked" until they are set.
2. **OpenAlex key.** Without a key, OpenAlex gives each IP address a small free daily allowance. A free key (`OPENALEX_API_KEY`) raises it. I recommend registering one. ⚠ VERIFY the current allowance on the OpenAlex site.
3. **Severities I chose.** Please confirm or change them in `config/scoring.yaml`:
   - `B2.not_found_other` (a book or report not found) is a Suggestion; `B2.not_found` (a journal article not found) is Major;
   - `B2.doi_incorrect` is its own Major finding, separate from minor mismatches;
   - A06 reports a missing DOI only when B2 did not find one. When B2 found the DOI, only B2 reports it, so the same DOI is not reported twice;
   - `B3.retracted` is Major, but it is not in "Fix before submitting". Citing a retracted paper can be correct, for example when discussing the retraction.
4. **Other settings I chose:**
   - the 300-page PDF limit;
   - GROBID used only for PDF uploads, and only for entries the rules read poorly;
   - a database type is used for the type statistics only when it is clear;
   - years more than 40 years back grouped into one "Before" column.
5. **Licences.**
   - pdfplumber and pdfminer.six are MIT.
   - pypdfium2 is BSD-3 or Apache-2.0.
   - GROBID is Apache-2.0 and runs as a separate container.
   - Crossref metadata and OpenAlex data (CC0) are free to reuse. ⚠ VERIFY these statements on the providers' current pages before the repository is made public.

## Known limitations

- **Crossref without a contact email.** While capturing the test answers without a contact email, Crossref answered bursts with 429. With `CONTACT_EMAIL` set, requests go to Crossref's polite pool.
- **Books and reports.** Many are missing from both databases, or are listed under a different edition. "Not found" for these does not mean the reference is wrong.
- **Search matches.** A reference with no DOI is matched by search. A very short or generic title can match the wrong record. The match needs title similarity of at least 90, the year within one, and the same first author, and the differences are shown so the author can judge.
- **Retraction data** comes from what Crossref and OpenAlex hold on the day of the check. Answers are cached for 7 days, so a retraction published inside that window shows on a later run.
- **Chart colour.** The charts use a blue (#257de0) instead of the app's teal accent. The teal failed the colour check for chart marks.
- **HawkScan.** The security scan could not run because no StackHawk API key is set in this environment.
