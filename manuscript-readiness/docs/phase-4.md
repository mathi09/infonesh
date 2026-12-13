# Phase 4: AI-assisted content review

This phase adds:
- the AI modules C1 to C13;
- quote verification for every AI finding;
- the Golden Thread alignment matrix;
- journal fit, added to the multi-journal comparison;
- token and cost logging, with a monthly AI limit per user;
- the AI fallback for structure detection (A1) when the rules are unsure.

Everything in this phase was tested with a scripted stand-in for the AI. No live AI call has been made, because no `ANTHROPIC_API_KEY` is set in this environment.

## What works

### The modules

| Code | Module | Text sent | Runs for |
|---|---|---|---|
| C1 | Title | title, abstract, keywords | all article types |
| C2 | Abstract | abstract, results, discussion and conclusion (to check that claims are supported) | all |
| C3 | Introduction | introduction | all |
| C4 | Literature review and theory | introduction and literature review | all |
| C5 | Methodology | methodology and results, with the checklist for the method used | all except conceptual papers |
| C6 | Results | results and methodology, with the same checklist | all except conceptual papers |
| C7 | Discussion | discussion, implications, limitations and results | all |
| C8 | Conclusion | conclusion and introduction (for the research questions) | all |
| C9 | Golden Thread alignment matrix | whole manuscript | all |
| C10 | Journal fit | title, abstract, keywords, introduction, conclusion, and the journal's aims and scope text | all, when the profile has aims and scope text |
| C11 | Contribution clarity | whole manuscript | all |
| C12 | Language and academic writing | whole manuscript | all |
| C13 | Simulated peer review (editor and two reviewers) | whole manuscript | all |

- **When a section was not detected,** the whole manuscript is sent instead, and the prompt says which sections were missing. The text sent for each module is set by `text:` in `config/rubrics.yaml`.
- **Never sent to the AI:** the reference list. Reference checking is done by Crossref and OpenAlex (Phase 3).
- **Rubrics:** `config/rubrics.yaml` holds, for each module, the criteria, guiding questions (English and Bahasa Melayu), weights and the article types each criterion applies to.
- **Method checklists:** `config/method_checklists.yaml` covers PLS-SEM, CB-SEM, regression, thematic analysis, systematic review with PRISMA and bibliometric analysis. The PLS-SEM list includes loadings, internal consistency reliability, AVE, HTMT, VIF, path coefficients with bootstrapping, R², f² and Q² or PLSpredict. Thresholds are in the YAML file so they can be changed. The checklist is chosen from words in the manuscript (for example "SmartPLS" or "PRISMA", listed under `detect:` in the file), or from the article type, and the report shows which one was used.
- **Prompts:** each module has its own versioned file in `backend/prompts/` (for example `c09_golden_thread/v1.md`), plus the shared rules in `ai_common/v1.md`. Every finding records the prompt version that produced it, and the report shows it under the finding.
- **Output:** the model must return JSON that matches a Pydantic schema. Output that does not match, or is cut off, is requested once more. A module whose output is still invalid is marked failed, and the rest of the report is produced.
- **Languages:** findings are written in the report language. Suggested rewrites stay in the manuscript language.

### Integrity rules applied to every AI finding

- **Quote check (rule 2).** Every finding quotes the manuscript, up to 30 words. The quote is searched for in the manuscript text with fuzzy matching (threshold 90, set in `config/ai_review.yaml`). Quotes shorter than 12 characters count as not found.
  - A finding whose quote is not found is kept and marked **Unverified** (the default), or dropped if you set `unlocated_quote: discard`. Unverified findings never lower the score.
  - Each one is logged with module and criterion, without the manuscript text.
- **Evidence type (rule 5):** every AI finding is tagged AI.
- **Severity:** AI findings can be Major, Minor or Suggestion. Critical is kept for rule-based desk-reject checks, so the AI cannot put a finding in "Fix before submitting".
- **No rewriting of sections (rule 6):** a suggested rewrite longer than 80 words is dropped. The finding stays.
- **C13 label (rule 4):** "Simulated review for self-assessment. Not a prediction of the editor's decision." It is shown in a box above the three reports, in both languages.
- **C10 (rule 1):** a scope phrase the model gives is kept only if it really occurs in the journal's aims and scope text. When the profile has no aims and scope text, C10 says so and does not run.
- **Notice before each run (rule 7):** the New Review page says which AI provider receives the manuscript text. When no provider is set it says that nothing is sent.

### Golden Thread alignment matrix (C9)

- One row for each line of argument: Problem → Gap → Research question → Objective → Hypothesis or proposition → Method → Result → Discussion → Conclusion.
- Each step is **Clear**, **Weak**, **Missing** or **Not applicable** (for example, no hypothesis in a qualitative paper). Each link to the next step is **linked**, **weak** or **broken**.
- Missing steps and broken links are red, weak ones amber. Each status also has its own icon, so colour is not the only signal.
- Clicking a step shows the model's note and the quoted passage.
- A summary line counts the lines of argument, missing steps and broken links.
- On a phone, the matrix scrolls sideways inside its own box.

### Journal fit in the comparison (C10)

- Each journal's report shows Strong, Moderate or Weak fit, the reasons with quotes, and the scope phrases matched.
- The comparison table has a scope fit column. Journals are sorted by the number of changes needed, then by revision effort, then by scope fit.
- The table still states that it ranks preparation effort and scope fit, not the chance of acceptance.

### Scoring

- C1 and C12 count towards Writing Quality. C2 to C4 and C7 to C9 and C11 count towards Theory and Argument. C5 and C6 count towards Methodology and Analysis. C10 counts towards Journal Fit.
- When the AI review did not run, Theory and Argument and Journal Fit show **Not checked** and are left out of the overall score. Methodology and Analysis is scored from the rule checks only and marked partial.

### Cost logging and monthly limits

- Every AI call is recorded in `usage_events` with module, prompt version, model, tokens in and out, and cached tokens. No manuscript text is stored there.
- The estimated cost is calculated only when you set the AI prices in `backend/.env` (`AI_PRICE_INPUT_PER_MTOK_USD` and the others). Without prices the report says the cost is not available.
- Each report shows a line with the number of requests, tokens and the cost.
- **Monthly limit:** each user can have a monthly AI limit in USD. When it is reached, the AI review is skipped with a clear message, and the rule checks and reference checks still run. The admin page for setting limits comes in Phase 6.
- **Prompt caching:** modules that read the whole manuscript send it as a shared first part of the request, so the provider can reuse it across modules. The first module runs alone so the shared part is stored before the others start.

### Structure detection fallback (A1)

- When the rules are unsure about the headings (confidence below 0.6, `structure.low_confidence` in `config/thresholds.yaml`) and the user has not labelled any headings, the short lines of the manuscript (up to 250 of them, each at most 14 words) are sent to the AI to label.
- A label is used only if it refers to a line that was sent and uses an allowed section name. A heading the user labelled always wins over an AI label.
- A1 then reports "Headings labelled by AI" as a Suggestion, so the user can check them on the structure page.

### When the AI is not available

- **No key set, the provider down, or the monthly limit reached:** C1 to C13 show "Not checked" with the reason, and the report is produced from the rule checks and reference checks.
- **One module fails:** only that module is marked failed, and the others still appear.
- **"Delete now" and the retention job** remove the AI findings, quotes, matrix, fit reasons and simulated reviews along with the manuscript. Only usage metadata stays.

## Test results

| Check | Result |
|---|---|
| pytest, whole backend | 508 passed, 1 skipped |
| New Phase 4 tests (`tests/test_ai_review.py`) | 21 tests |
| Planted errors (rule checks A1 to A14, B2, B3) | 45 of 45 caught (100%), unchanged |
| Linter (ruff) and TypeScript type check | clean |
| Production build of the web interface | succeeds |
| UI text check, English and Bahasa Melayu | same keys and placeholders in both |
| Browser walkthrough on the offline demo, desktop and phone | no browser errors, no sideways scrolling of the page |

The AI tests use a scripted stand-in (`tests/ai_fakes.py`) that quotes real sentences from the test manuscripts and also returns some invented quotes on purpose. Among other things they show that:
- every prompt renders with no placeholder left, and the reference list is never in the text sent;
- output that does not match the schema is rejected, and an AI finding cannot be Critical;
- an exact quote, a quote with different case or spacing, and a quote with a small typing difference are all found; an invented quote is not;
- invented quotes are marked Unverified or dropped, depending on the setting;
- each finding carries evidence type AI and its prompt version;
- C5 and C6 do not run for a conceptual paper, and C10 does not run without aims and scope text;
- C10 keeps only scope phrases that occur in the scope text;
- a full review through the API with one module failing still gives a complete report, in English and in Bahasa Melayu;
- when the AI is unavailable, the report is still produced and the AI categories show Not checked;
- the monthly limit stops the AI review and nothing else;
- the structure fallback runs only when confidence is low, and user labels take priority;
- "Delete now" removes the AI text.

**About the planted error "a hypothesis without supporting argument".** The rule check still catches a hypothesis that is never developed in the literature review. The quality of the argument is now judged by C4. Because no live AI was available, C4's detection of this error could not be measured. The stand-in only shows that the pipeline carries such a finding through.

## Screenshots

These come from the offline demo with the scripted stand-in, so the finding texts are placeholders ("Offline demo finding", "problem summary"). They show the layout, not real review content.

In `docs/phase-4/screenshots/`:

1. `01-desktop-golden-thread.png`: the Golden Thread matrix
2. `02-desktop-golden-thread-open.png`: a missing step opened, with its note
3. `03-desktop-ai-overview.png`: AI review summary, provider, checklist used and AI use line
4. `04-desktop-fit-b.png`: journal fit with reasons and matched scope phrases
5. `05-desktop-contribution.png`: contribution clarity
6. `06-desktop-ai-issue.png`: an AI finding in the issue list, with quote and prompt version
7. `07-desktop-simulated.png`: simulated peer review with the label
8. `08-desktop-comparison.png`: comparison table with the scope fit column
9. `09-desktop-golden-thread-ms.png`: the matrix in Bahasa Melayu
10. `10-phone-golden-thread.png`: the matrix on a phone
11. `11-phone-simulated.png`: simulated review on a phone

## Not done in Phase 4

- **No live AI run.** Prompts, rubrics and checklists have not been tried on a real model. The first live runs should be checked by hand.
- **OpenAI and Gemini** are still stubs that report "Not available yet". Only the Anthropic provider is implemented.
- **Admin page for monthly limits and AI prices** comes in Phase 6. Until then they are set in the database and `.env`.
- Everything listed for Phases 5 and 6 in the master prompt.

## Please check

1. **Rubrics and checklists.** The criteria, guiding questions and PLS-SEM thresholds in `config/rubrics.yaml` and `config/method_checklists.yaml` are starting values. Please read them as a methods expert. ⚠ VERIFY the thresholds against the sources you teach from (for example, the current edition of Hair et al. for PLS-SEM).
2. **Unverified or discard.** I kept unverified findings, marked as such, rather than dropping them. Change `unlocated_quote` if you prefer.
3. **Severity ceiling.** AI findings stop at Major. Tell me if you want any AI module to be able to raise a Critical finding.
4. **Score weights** for the AI categories are in `config/scoring.yaml`.
5. **AI prices.** Set them from Anthropic's current price page if you want cost figures. ⚠ VERIFY the price for the model you choose.
6. **Bahasa Melayu text.** The rubric questions, labels and the C13 label in Malay need a native speaker's check.

## Known limitations

- **The model's judgement can be wrong.** The quote check proves only that the quoted passage exists, not that the finding is right.
- **Long manuscripts.** Text over 60,000 words (`max_text_words`) is cut for the AI review. The prompt tells the model where the text was cut, but the report does not yet show it.
- **Cost.** A full review sends the whole manuscript several times. Prompt caching reduces the cost of the repeats, but only for providers that support it.
- **HawkScan.** The security scan could not run because no StackHawk API key is set in this environment.
