# Phase 2 notes

Date: 11 December 2026. Scope from the master prompt: journal search and identification (6.1); guideline retrieval with DOAJ, publisher adapters, generic crawler, linked documents and manual fallback (6.3); the AI provider interface, used only for requirement extraction with provenance and confidence (6.4); indexing and legitimacy checks with whatever keys and files are configured (6.2); freshness tracking (6.5); multi-journal selection and the comparison table for rule-based checks; the `check-adapters` command.

## What works

**Journal search (6.1)**
- One search box takes a journal title or an ISSN. Results come from Crossref and OpenAlex and are merged by ISSN.
- Each result shows the official title, print and online ISSN, publisher, homepage and open-access status, with the source of each.
- When several journals have similar names, all of them are listed and the user must pick one. Nothing is chosen automatically.
- A review can include up to 5 journals (`MAX_JOURNALS_PER_RUN`).

**Guideline retrieval (6.3)**, tried in this order for each journal:
1. DOAJ: for open-access journals, the author-instructions and aims-and-scope links in the DOAJ record.
2. Publisher adapters in `config/publishers.yaml`: Springer Nature, MDPI, OJS journals, Elsevier, Emerald, Taylor & Francis, Wiley, SAGE and IEEE. Each adapter names one example journal and its expected page.
3. The generic crawler: starts at the official homepage and follows links on the same domain whose text matches an editable list in English and Bahasa Melayu ("guide for authors", "panduan penulis", "arahan kepada penulis" and others). Depth 2, at most 15 pages per journal.
4. Linked documents: PDF and Word guideline files, and pages on the same domain for reference style, ethics or AI policy. They count towards the 15-page limit.
5. Manual route: the user pastes the guideline text or uploads the page saved as PDF. The rest of the pipeline is the same.

**Website access rules (Section 4, rule 8)**
- The User-Agent names the system and gives the contact email. Without a contact email the connector does not run and the screen says why.
- robots.txt is read and obeyed. At most one request per second per host.
- A 403, a bot challenge (also one sent with HTTP 200), a CAPTCHA or a login wall stops the connector for that site. There are no retries, no proxies and no browser disguise. The journal is marked "Could not access automatically" and the page opens on the manual route.
- The headless browser (Playwright, Chromium) is used only for pages whose content needs JavaScript, and it follows the same limits.
- Every page fetched is listed on the profile's **Sources** tab with its status, retrieval date, word count, content hash and how it was found.

**Requirement extraction (6.4)**
- The AI provider interface has a Claude implementation and stubs for OpenAI and Gemini that report "not available". Model, effort, output limit and timeout come from `backend/.env`.
- Only the text of the public guideline pages is sent to the AI. Manuscript text is not sent in Phase 2, and a test checks this.
- Every value carries the exact source sentence, the page URL, the retrieval date and a confidence level. The system checks that each quoted sentence really is on the page; a value whose sentence cannot be found is dropped. When two pages disagree, the value becomes Low confidence.
- High-confidence values are used by the rule checks and labelled "Auto-extracted from [page] on [date]". Medium and Low values give "Check", never "Fail".
- A field the pages do not mention shows "Not stated in the journal's guidelines". No default is filled in.
- The user can confirm or correct any value. Confirmed and hand-entered values are kept across refreshes. A confirmed value is reopened only when its source sentence changes on the journal's page.

**Indexing and legitimacy (6.2)**. Each line shows its source and date, or "Not checked" when the source is not set up.
- Scopus: through the Elsevier Serial Title API when `ELSEVIER_API_KEY` is set. No key here, so it shows "Not checked".
- Web of Science: from the Master Journal List file once loaded. The Clarivate API is not connected (see "Not done"). *Added after Phase 7: the Clarivate Web of Science Journals API, see `docs/after-phase-7.md`.*
- SJR quartile: from the SCImago file once loaded.
- Scopus discontinued titles: from Elsevier's list once loaded.
- Retraction Watch hijacked-journal list: from its file once loaded.
- DOAJ: live lookup.
- Hijacked-journal warning: the homepage domain the user reached is compared with the homepages recorded by OpenAlex, DOAJ and Scopus. Any mismatch is flagged. Crossref's journal records hold no homepage, so Crossref cannot be used for this.
- List files are loaded with `app.cli load-index-file`. The upload page for the Master Admin comes in Phase 6.

**Freshness and change tracking (6.5)**
- A connected profile is refreshed when it is older than 30 days (`PROFILE_REFRESH_DAYS`) and before every review that uses it. If its pages were fetched in the last 60 minutes, the refresh before a review is skipped (`config/connector.yaml`).
- Pages whose content hash has not changed are not sent to the AI again.
- When guidelines change, the profile's **Changes** list shows the old value, the new value and the source sentence. Users who reviewed against that journal in the last 90 days (`CHANGE_NOTICE_DAYS`) get a notice on their dashboard.
- Scheduled jobs (with Celery beat): connected profiles past the refresh period, daily; shared profiles, on the 1st of each month. The monthly run reports which journals could not be reached. Without Celery, run `make refresh-profiles` from cron.

**Templates and manual profiles (6.6)**
- Publisher templates are offered only when retrieval failed and the user has no text to paste. Template values fill empty fields only, as "Check", labelled "Template: confirm against the journal's current guidelines".
- Hand-made profiles work as in Phase 1. Profiles last verified more than 12 months ago carry a warning.

**Multi-journal comparison (Section 8)**
- One row per journal: indexing and metrics with sources, open access, pass/check/fail counts, the specific changes needed (for example "cut 1,850 words" or "add a data availability statement"), and the effort as Low, Medium or High. Rows are sorted by fewest changes.
- The table states that it ranks preparation effort and scope fit, not the chance of acceptance. Scope fit shows "Not available yet" until Phase 4.
- Effort points per change are in `config/comparison.yaml`.
- Each journal keeps its own full report tab. The report's journal panel shows identity, indexing, open access with its source, legitimacy warnings, the guideline pages used, and the fields still marked "Check".

**`check-adapters` command**: `make check-adapters` tries each publisher adapter on its example journal on the live web and reports, for each one, whether it works, is blocked, failed to load in time, or no longer finds the expected page (layout change). `--json file` writes the result to a file.

## Test results

| Check | Result |
|---|---|
| pytest, whole backend | 414 passed |
| Connector tests (no live website touched) | 65 of the 414 |
| Linter (ruff) and TypeScript type check | clean |
| Production build of the web interface | succeeds |
| UI text check, English and Bahasa Melayu | same keys and placeholders in both; no em or en dashes |
| Browser walkthrough on the offline demo (screenshots below) | no browser errors |

The connector tests use saved copies of real pages and API answers (listed in `backend/tests/fixtures/connector/SOURCES.md`). Among other things they show that:
- the User-Agent carries the system name and contact email, and Crossref gets its `mailto`;
- robots.txt is obeyed and requests to one host are at least one second apart;
- the Emerald and Wiley bot-challenge pages, a challenge sent with HTTP 200 and a login wall all stop the connector, and the journal moves to the manual route;
- the Taylor & Francis robots.txt rule stops retrieval of the instructions page;
- similar journal names force a choice;
- the crawler finds English and Malay link texts and keeps to its depth and page limits;
- Medium confidence gives "Check", not "Fail";
- a guideline change is tracked and recent reviewers are notified;
- a confirmed value survives a refresh until its sentence changes;
- a hand-entered value is never overwritten;
- no text beyond the public pages is sent to the AI;
- the Claude request sends no temperature, enables the server-side fallback, handles refusals and errors, and retries a truncated answer once;
- the comparison table sorts journals and lists the changes needed.

The Phase 1 rule results are unchanged: 44 of 44 planted errors caught, and no issues raised on the clean manuscripts.

## Screenshots

These come from the offline demo, which uses the saved pages and a rule-based stand-in for the AI. Values found in the demo are therefore fewer than a live run would find.

In `docs/phase-2/screenshots/`:

1. `01-journal-search.png`: search by title, with several candidates to choose from
2. `02-springer-requirements.png`: Small Business Economics: values with source sentence, link and date; Medium values marked "Check"
3. `03-springer-sources.png`: pages fetched, how each was found, and their status
4. `04-blocked-journal-manual-route.png`: Emerald journal: "Could not access automatically", stopped at the bot check, opened on the paste tab
5. `05-pending-retrieval.png`: a new journal while its guidelines are being retrieved
6. `06-pasted-guidelines.png`: the same journal after the guideline text was pasted
7. `07-ojs-journal.png`: a Malaysian OJS journal (MJLIS)
8. `08-new-review-four-journals.png`: one manuscript against four journals
9. `09-comparison.png`: comparison table, sorted by fewest changes
10. `10-report-journal-panel.png`: journal panel at the top of a report
11. `11-comparison-report-in-malay.png`: comparison with the report language set to Bahasa Melayu

## Not done in Phase 2

- **No live run yet.** The connector needs `CONTACT_EMAIL` and live extraction needs `ANTHROPIC_API_KEY`; neither is set here. For that reason `check-adapters` has not been run against the live sites; the adapter notes in `config/publishers.yaml` come from the manual check on 10 December 2026.
- **Clarivate API.** Web of Science uses the Master Journal List file only. If the university licenses a Clarivate journal API, it can be added later; until then a Clarivate key alone gives "Not checked". *Added after Phase 7, see `docs/after-phase-7.md`.*
- **Shared profile library.** Profiles can be private or shared, and the monthly job refreshes shared ones, but the Master Admin page for publishing profiles comes in Phase 6, as does the page for uploading indexing files.
- **Notices by email.** Change notices appear on the dashboard. Email needs the mail setup in Phase 6.
- **Scope fit** in the comparison table (Phase 4).
- Everything listed for Phases 3 to 6 in the master prompt.

## Please check before Phase 3

1. **Contact email and system name.** They go into every request to journal sites, Crossref, OpenAlex and DOAJ. Set them in `backend/.env` (`CONTACT_EMAIL`, `USER_AGENT_NAME`).
2. **Elsevier key and terms.** Elsevier's API policy appears to require that journal metrics link back to Scopus and limits how they may be shown to other users. Please confirm with the UUM library what the university's Scopus licence allows before a key is entered. ⚠ VERIFY
3. **Indexing list files.** The column names in `config/indexing_lists.yaml`, and the download locations and terms for the SCImago, Master Journal List, Scopus discontinued and Retraction Watch files, are ⚠ VERIFY. They need checking against the files you download.
4. **Publisher templates.** The Elsevier highlights values were checked on Elsevier's highlights page on 10 December 2026. The Emerald structured-abstract template is ⚠ NOT VERIFIED. The other templates hold the field structure only.
5. **Publishers that block automated access.** ScienceDirect, Emerald, Wiley and SAGE answered with a bot challenge (HTTP 403), and Taylor & Francis's robots.txt disallows its instructions page. These journals will go to the manual route. That follows the rule in Section 4; the system does not try to get around it.
6. **Settings that are my choices, not the prompt's:** the 60-minute window that skips a refresh just before a review, and the effort points in `config/comparison.yaml`.

## Known limitations

- **Temperature.** The prompt asks for temperature to come from the environment. The current Claude models reject a temperature setting, so `AI_TEMPERATURE` is read but not sent to Claude. Effort (`AI_EFFORT`) is the control instead. The setting stays for other providers that accept it.
- **Server-side fallback.** If Claude declines a request, the server-side fallback (`AI_FALLBACKS=default`) lets Anthropic retry on another model. Set it empty to switch this off.
- **Cut-off answers.** If the AI's answer is cut off by the output limit (`AI_MAX_TOKENS`), the request is tried once more. If it is cut off again, the job reports "AI answer was cut off". Raise `AI_MAX_TOKENS` if this happens often.
- **DOAJ and Sustainability.** DOAJ returned no record for Sustainability (ISSN 2071-1050) on 10 December 2026, and OpenAlex also reports it as not in DOAJ, so the system shows "Not listed" with both sources. This reports what the two sources say; it is not a judgement on the journal.
- **The UUM and UKM e-journal servers** did not answer in time on the day of the manual check. The OJS adapter was tested on MJLIS instead.
- **The saved publisher pages** in `backend/tests/fixtures/connector/pages/` are copies of other organisations' content. Before the repository is made public, check the publishers' terms or replace them with hand-written stand-ins.
- **HawkScan.** The security scan could not run because no StackHawk API key is set in this environment.
