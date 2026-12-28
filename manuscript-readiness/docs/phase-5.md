# Phase 5: exports, version comparison and the pre-submission checklist

This phase adds:
- the manuscript with Word comments at each open issue;
- the report as .docx and .pdf, in English or Bahasa Melayu;
- version comparison: score change, and issues grouped as Fixed, Still open and New;
- the pre-submission checklist.

All of it was tested offline. The AI findings in the screenshots come from the scripted stand-in, so they are placeholders, not a real review.

## What works

### Manuscript with Word comments

- **Download:** the button "Manuscript with Word comments" on each journal tab of a review.
- **What you get:** your own .docx with one Word comment for each open issue of that journal. Each comment gives severity, evidence type (Rule, Database or AI), module, the problem, why it matters and the suggested fix.
- **Where comments go:** each comment covers the exact words the issue quotes. It is placed by paragraph number and character position from the parser, which counts body paragraphs and table cells in document order.
- **Findings without a place:** findings with no location, and AI findings marked Unverified, go into one general comment at the top of the document. This includes missing declarations and anything about the file as a whole.
- **What stays the same:** the text of the manuscript and any comments already in the file. Tests check both.
- **How it is written:** python-docx 1.2 supports comments (`Document.add_comment`), so no hand-written `comments.xml` was needed. A run is split only where a quote starts or ends inside it.
- **Not available:**
  - for PDF uploads, because there is no Word file to annotate;
  - after the manuscript is deleted (Delete now or the retention period). The report exports still work then, because they hold no manuscript text.
- **Settings:** `backend/config/exports.yaml` sets which statuses get comments (default: Open only), whether Unverified findings are included, the comment author name ("Readiness Checker") and the maximum comment length.

### Report as .docx and .pdf

- **Content:** the same as the report page, in this order:
  - review details and the integrity notices;
  - the journal comparison, when more than one journal was chosen;
  - the readiness score with its explanation;
  - Fix before submitting;
  - the journal panel: indexing, metrics, open access and guideline pages, each with source and date;
  - the requirements table with the source of each value;
  - the AI review: Golden Thread matrix, journal fit and contribution;
  - all issues by severity;
  - reference verification and statistics;
  - the simulated review with its label;
  - the checklist.
- **Language:** the report language is chosen on the review page. Both languages were checked page by page.
- **Word file:** it carries no author name in its properties. Column widths are written both as cell widths (read by Word) and as the table grid (read by LibreOffice). The layout was checked in LibreOffice only.
- **PDF:** built with ReportLab (BSD licence), using the DejaVu Sans font so Malay text and symbols such as ≥ and → print correctly. Without the font, the PDF falls back to Helvetica and replaces those symbols. On a server, install `fonts-dejavu-core`, or set `PDF_FONT_DIR`.

### Version comparison

- **Starting a new version:** on **My manuscripts**, "Upload revised version" opens New review. The journals, article type, report language and author names from the review of the previous version are filled in.
- **Opening the comparison:** a review of version 2 or later has a "Compare with the previous version" button. **Compare versions** in the menu lets you choose any two finished reviews of the same manuscript.
- **What is shown for each journal reviewed both times:**
  - the overall score before and after, and the change for each category;
  - the issues in three groups: **New**, **Still open** and **Fixed**, most serious first. Long groups show six items and a "Show all" button.
- **How two issues are matched,** in this order:
  1. the same fingerprint (rule, quote and details);
  2. the same rule with a quote at least 85% similar, which catches small edits around the problem;
  3. the same rule with no quote, in the same section.
- **Ignored issues:** an issue you ignored in the earlier review and that is still there is listed as Still open, with your earlier reason shown.
- **Notes the comparison adds:**
  - when the journal profile or the configuration changed between the two reviews, because the score can then move for reasons other than your edits;
  - which journals were reviewed only once.
- **What it does not mean:** a lower issue count means the checks found fewer problems. It does not predict the editor's decision. The page says so.
- **Settings:** the similarity threshold and the score change treated as "No change" are in `backend/config/versions.yaml`.

### Pre-submission checklist

The checklist is shown on each journal's report. You can tick each item and add a note. Ticks and notes are kept per journal.

| Item | What the system does |
|---|---|
| Cover letter | Lists points to cover: journal and article type, scope fit (from C10 when it ran), the contribution as the manuscript states it (from C11), originality, author approval, funding and conflicts, and anonymisation when the journal is double-blind. |
| Suggested reviewers | Guidance only. **It never suggests names.** |
| ORCID iD | Looks for ORCID iDs in the manuscript. Warns that they identify authors when the journal is double-blind. |
| Author contributions (CRediT) | Found or not found, and whether the journal profile requires it. |
| Data availability | Found or not found, and whether the journal profile requires it. |
| Generative AI use disclosure | Found or not found, and whether the journal profile requires it. |
| Permissions for reused figures and tables | Lists captions marked as adapted, reproduced or with a source line (English and Malay wording). |

- **Required or not:** "Required" comes from the journal profile. When the profile does not say, the item says to check the submission instructions.
- **After the manuscript is deleted:** the checklist keeps what was found and your ticks. Quotes and notes are removed.
- **Settings:** the wording lists are in `backend/config/checklist.yaml`.

### Other changes

- The requirements table in the exports now reads as words: "max: 9000; counts references; counts tables" instead of raw settings. The Source column says how each value was obtained:
  - "Entered by hand" or the page it came from;
  - "confirmed by you" when you confirmed the value;
  - the confidence level for values extracted automatically;
  - the date.
- The missing-declaration message now reads correctly for any declaration name: "The journal requires this declaration, but it was not found: Author contributions (CRediT)."
- **Database:** migration `0005` adds two encrypted columns to `run_targets`. It upgrades and downgrades cleanly, and `alembic check` finds no difference from the models.

## Tests

- **Results:** 525 passed and 1 skipped, across the whole backend. The new file `backend/tests/test_exports.py` has 17 tests.
- **Word comments:**
  - a comment covers exactly the quoted words, even when the quote crosses Word runs;
  - the manuscript text is unchanged;
  - existing comments are kept;
  - unlocated findings go into one general comment;
  - the paragraph numbering matches the parser.
- **Commented manuscript from a real review:**
  - comments cover quotes from the report;
  - a PDF upload is refused with a message;
  - after Delete now it is refused, while the report exports still work.
- **Reports:**
  - .docx and .pdf open in both languages;
  - they contain the comparison and the integrity notice;
  - with the AI stand-in, they contain the Golden Thread section and the label for the simulated review, word for word.
- **Checklist:**
  - detection of each item;
  - ticks and notes are kept, and are separate for each journal;
  - an unknown item is refused;
  - purging removes quotes and notes but keeps ticks.
- **Version comparison:**
  - each of the three matching steps;
  - a different rule with the same quote is never matched;
  - planted version 1 against clean version 2: scores go up and more than ten issues are fixed per journal;
  - the planted citation-style mismatch for journal B stays open;
  - comparing a review with itself is refused, and so are reviews with no journal in common.
- **Web pages:** the build and type check pass. Screenshots on desktop and phone show no horizontal overflow and no browser errors.

## Screenshots

In `docs/phase-5/screenshots/`:
1. `01-review-page-downloads.png`: the review page of version 2, with the version chip, "Compare with the previous version" and the three downloads.
2. `02-checklist.png` and `03-checklist-phone.png`: the checklist with one item ticked and a saved note.
3. `04-word-comments.png`: a page of the commented manuscript, opened in LibreOffice with comments in the margin.
4. `05-report-pdf-en.png` and `06-report-pdf-ms.png`: the first page of the PDF report in English and Malay.
5. `07-report-docx-requirements.png`: the requirements table in the Word report.
6. `08-compare-versions.png`, `09-compare-journal.png`, `10-compare-malay.png` and `11-compare-phone.png`: the Compare versions page.

## Not done in this phase

- **Sign-in, roles, the admin pages and deployment:** Phase 6.
- **Comments in the PDF report:** a PDF report is generated, but comments go only into the .docx manuscript.
- **Tracked changes:** suggested rewrites are shown in comments, not as tracked changes, so the author decides each one.

## Points to check

- **Word versions:** the commented manuscript was opened with python-docx and LibreOffice here. Please open one in your own Word version to confirm that the comments sit where you expect.
- **Malay text:** the new Bahasa Melayu text needs a native speaker to read it.
