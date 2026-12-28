# Phase 7: LaTeX and PDF input, more interface languages, batch review

The prompt lists Phase 7 as optional. It adds:
- **LaTeX input:** a single .tex file, or a whole project as a .zip (for example the source download from Overleaf);
- **PDF improvements:** page numbers on every issue, a PDF copy with a note at each issue, and a cleaned PDF copy for double-blind review;
- **three more interface languages:** Mandarin (Simplified Chinese), Tamil and Arabic, with a right-to-left layout for Arabic. All three are drafts;
- **batch review for supervisors:** several manuscripts reviewed against the same journals, then compared side by side.

Everything was tested offline: saved journal pages, saved Crossref and OpenAlex answers and a scripted stand-in for the AI. See "Not checked here" below.

## What works

### LaTeX input

- **Upload:** a .tex file, or a .zip of the project. The upload page accepts .docx, .pdf, .tex and .zip.
- **Nothing is compiled or run.** The source is read as text, in memory. Nothing in the archive is written to disk.
  - In a .zip only the .tex, .bib and .bbl files are opened. Figures and other files are ignored.
  - An archive is refused if it:
    - is encrypted;
    - has paths outside the project folder;
    - has more than 2,000 files;
    - holds more than 20 MB of text;
    - has a file that unpacks to more than 200 times its packed size.
- **Main file:** the file that has both `\documentclass` and `\begin{document}`. If several do, files named main.tex, manuscript.tex, paper.tex or article.tex come first.
- **Included files:** `\input`, `\include`, `\subfile` and `\import` are followed, up to 8 levels deep. Comments, `\begin{comment}` blocks and `\iffalse` blocks are skipped.
- **What the reader rebuilds:**
  - the title and author block, abstract and keywords;
  - the section headings;
  - paragraphs, with italic text kept for the Malay italics check (A11);
  - lists, footnotes and table cells;
  - figure and table captions with their numbers;
  - cross-references (`\ref`);
  - citations, shown as the compiled paper would show them (author-date or numbered);
  - the reference list, from `thebibliography`, a .bbl file or the .bib files.

  Display maths is skipped, because it is not prose.
- **All checks run on LaTeX as on Word files:** the rule checks, reference verification and the AI review. Five new issues are specific to LaTeX:

| Issue | Severity |
|---|---|
| A file named in `\input` or `\include` is not in the upload, so its text was not checked | Major |
| The .bib file is not in the upload | Major |
| A citation key has no entry in the bibliography (LaTeX would print "?") | Major |
| A `\ref` points to a label that is never defined (LaTeX would print "??") | Major |
| The reference list is generated from the .bib file, so its layout depends on the bibliography style and the layout checks were skipped | Suggestion |

  Problems in the .bib data, such as a missing DOI or year, are still reported.
- **Blind review (A13):** a `pdfauthor` value or similar PDF setting in `\hypersetup` or the hyperref options is reported, because the compiled PDF would carry it.
- **Downloads:** the report as .docx, .pdf and JSON. A LaTeX upload has **no** annotated copy and **no** cleaned copy. Changes belong in the source, and the report says where.

### PDF improvements

PDF input itself came in Phase 3. Phase 7 adds:
- **Page numbers:** every issue in a PDF manuscript shows its page ("p. 4"), in the issue list and in the exported reports.
- **Annotated PDF:** a copy of the manuscript with a note at each issue.
  - Where the quote can be found on the page, the note is a yellow highlight over the quote, with the comment as the highlight's note.
  - Where it cannot be found (a word split by a hyphen at a line end, a ligature, text inside a figure), the note is a sticky note in the margin beside the paragraph.
  - Issues with no location go into one note on page 1.
  - The notes are standard PDF annotations, signed "Readiness Checker". The copy keeps the original metadata, because it is the author's own working copy.
- **Cleaned PDF for double-blind review:** a copy without:
  - the document information (Author, Creator, Producer, Company and the rest);
  - the XMP metadata;
  - application data on each page.

  The author name of every existing comment becomes "Anonymous". The page content is not changed: names in the text itself are reported by A13, and the author must remove them in the source file.
- **Limits:** 300 pages. A file with fewer than 300 letters in total is treated as a scan without a text layer and refused, because there is no OCR.

### More interface languages

- **New interface languages:** Mandarin (Simplified Chinese), Tamil and Arabic. All three can be picked in the header.
  - Each covers 698 strings, every interface string outside the Master Admin pages.
  - The Master Admin pages (160 strings) stay in English in these three languages.
  - Any text without a translation falls back to English.
- **All three are drafts.** I translated them myself. A footer on every page says that a native speaker has not checked the translation yet.
- **Arabic layout:** right to left, with mirrored spacing, borders and alignment on every page. Each line of text takes its direction from its first letter. That way English and Malay content (reports, quotes, journal text) still reads left to right inside the Arabic layout. Dates use the Arabic month names with Latin digits.
- **Unchanged:**
  - Reports, exports and emails are still in English or Bahasa Melayu, as the prompt's report-language choice says.
  - A few texts come from the server and stay in English in the draft languages, such as the notice before a run and the article-type names.
- **Adding another language** is still a file change only, with no code change:
  1. add `frontend/messages/<code>.json`;
  2. add one line to `frontend/messages/locales.json`, with `"dir": "rtl"` for a right-to-left script and `"draft": true` until it is checked.

### Batch review for supervisors

- **New batch** (from the dashboard or the Batch review link):
  - upload up to 10 manuscripts (`MAX_BATCH_SIZE`, which the Master Admin can set from 1 to 50);
  - give each one a label and an article type, and optionally author names;
  - pick the target journals and the report language, the same for every manuscript.
- **Notice before starting:** the page asks the supervisor to upload a student's manuscript only with the student's permission. It also says that the text goes to the AI provider as for any review.
- **Limits:** each manuscript counts as one review against the hourly and monthly AI limits. A batch larger than the hourly allowance is refused before anything starts, and a refused batch uses none of the allowance.
- **Reports:** each manuscript gets its own full report, exactly as in a single review.
- **The batch page shows:**
  - progress for each manuscript;
  - for each journal, a comparison table with the readiness score, the category scores, the "Fix before submitting" count, the issue counts by severity, and the requirement results (failed, to check);
  - **Issues found in several manuscripts:** issues that appear in at least two finished reviews, with how many manuscripts have each one. This is meant for a group workshop or feedback session.
- **Download:** the comparison as an Excel workbook, with one sheet per journal plus the shared issues. It holds metadata and scores only, never manuscript text.
- **Delete batch** deletes every manuscript in the batch at once. The batch name and labels are stored encrypted. Once no manuscript of a batch is left, the name is removed too, because it can name a class or a student.
- **Ownership:** only the supervisor who started a batch can see it. The students do not get accounts through it.

## Tests

- **Backend suite:** 626 passed, 1 skipped (the slot for planted errors in modules from later phases; none are left). Ruff lint passes. The planted-error summary (`backend/tests/reports/detection_summary.md`) still detects 45 of 45. New and extended test files:
  - `tests/test_latex_input.py` (29 tests). It builds LaTeX projects in the same way as the Word fixtures and checks:
    - the planted errors;
    - archive safety;
    - missing files;
    - undefined citations and labels;
    - natbib and biblatex citation modes;
    - .bbl and thebibliography input;
    - Malay headings.
  - `tests/test_pdf_input.py` (22 tests): adds page numbers, the annotated copy (highlights and margin notes) and the cleaned copy;
  - `tests/test_batches.py` (8): limits, ownership, the comparison, the shared-issues list, the Excel download, deletion and the retention purge;
  - `tests/test_frontend_messages.py` (13): every listed language has a file, the draft languages cover every non-admin key and keep every placeholder, there are no em dashes, and Arabic text starts with an Arabic letter;
  - `tests/test_security.py`: the new upload types.
- **Database migrations:** `0007` (batches) and `0008` (page numbers) upgrade, downgrade and upgrade again on a fresh database.
- **Web interface:** type check, formatting check and production build pass.
- **Browser walkthrough** (Playwright, desktop and phone). It covered:
  - a batch of three Word manuscripts against two journals;
  - an Overleaf-style .zip;
  - a PDF, with the annotated and cleaned copies downloaded and opened;
  - the report and batch pages in Arabic;
  - the dashboard in Chinese;
  - the new-review page and the admin page in Tamil;
  - an Arabic report on a phone.

  No browser errors and no horizontal overflow.
- **Annotated PDF check:** the walkthrough's copy had 8 pages and 37 notes, and the highlights sat on the quoted text when rendered. The cleaned copy had no metadata and no notes.

## Screenshots

In `docs/phase-7/screenshots/`:
1. `01` to `03b`: a new batch, the comparison for one journal, the issues shared by several manuscripts.
2. `04` to `06`: the LaTeX upload, its report, and its downloads (no annotated or cleaned copy).
3. `07`, `08` and `15`: PDF issues with page numbers, the PDF downloads, and page 1 of the annotated PDF.
4. `09`, `10` and `14`: the report and batch pages in Arabic, and the Arabic report on a phone.
5. `11` to `13`: the dashboard in Chinese, the new-review page in Tamil, and the admin page in Tamil falling back to English.

The manuscripts are the synthetic test fixtures. The scores and AI findings come from the offline stand-in, not from a real review.

## Problems found and fixed during the walkthrough

- The list of issues shared by several manuscripts also showed issues found in only one manuscript. It now holds only issues in at least two, and a test checks this.
- English text inside the Arabic layout showed its full stop at the start of the line. Each block of text now takes its direction from its own first letter.
- Dates on the Arabic pages were in English. Dates now follow the interface language.

## Not checked here

- **No live AI, Crossref, OpenAlex, DOAJ or journal-site calls through the system**, for the same reason as in Phase 6: no contact email and no Anthropic key are set here.
- **Real Overleaf projects:** tested with projects I built for the tests, not with downloads from Overleaf. ⚠ VERIFY with two or three of your own projects. In particular, check how Overleaf names the folders inside its .zip.
- **PDF readers:** the notes are standard PDF annotations. I checked them by reading the file back and by rendering page 1. ⚠ VERIFY that they show in the readers your students use (Acrobat, Preview, Edge, a phone reader).
- **HawkScan** was not run: no StackHawk API key is set in this environment.

## My own choices (change them if you prefer)

- Batch size 10 by default. A batch uses the same hourly AI allowance as single reviews.
- The shared-issues list starts at two manuscripts.
- A LaTeX upload has no annotated or cleaned copy (see the options below).
- **Citation mode for LaTeX:** I work out whether the paper shows author-date or numbered citations from the natbib or biblatex options and the bibliography style name. This is a heuristic. ⚠ VERIFY on your own templates. When it guesses wrong, the citation checks (A5) can report false mismatches.
- **Malay LaTeX:** the babel and polyglossia language names `malay`, `bahasam`, `bahasa` and `bahasai` mark a manuscript as Malay. `bahasai` is Indonesian in babel; I included it because the Malay heading dictionary mostly fits Indonesian headings. ⚠ VERIFY these names against current babel documentation, and tell me if Indonesian manuscripts should be left out.
- **Dates:** the date formats for Tamil (`ta-MY`) and Chinese (`zh-CN`) come from the browser. ⚠ VERIFY that they read naturally.

## Options I did not add (the prompt does not ask for them)

1. **Annotated copy for LaTeX:** the .tex source returned with `% REVIEW:` comment lines at each issue.
2. **OCR for scanned PDFs** (for example with Tesseract). It would make the quotes less reliable, so quote verification would discard more AI findings.
3. **Footnotes in PDFs:** typeset journal PDFs keep footnotes in the text flow. Separating them needs a layout model per publisher.
4. **Names in PDF comment text:** the cleaned copy changes the author of each comment to "Anonymous", but the comment text itself is not scanned for names.
5. **Reports in Mandarin, Tamil or Arabic:** the report and issue texts (about 900 strings per language), plus a PDF font for Chinese and Tamil, which the DejaVu fonts do not cover.

Tell me which of these you want.

## Points to check

- **Translations:** a native speaker should read the Chinese, Tamil and Arabic files (`frontend/messages/zh.json`, `ta.json`, `ar.json`), as well as the new Malay text for batches, LaTeX and PDF.
- **Asking students' permission:** the batch page asks the supervisor to have each student's permission. ⚠ VERIFY whether your university needs written consent, or ethics approval for workshop use.
