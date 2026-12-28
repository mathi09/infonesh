# Phase 6: accounts, the Master Admin pages and deployment

This phase adds:
- accounts with email verification, password reset, roles and rate limits;
- the Master Admin pages;
- monthly AI spending limits per user;
- the complete English and Bahasa Melayu interface;
- the Docker Compose set-up with nginx and HTTPS, a backup script and the server guide (`docs/deployment.md`).

Everything was tested in this build environment without a mail server, without Docker and without live AI. See "Not checked here" below.

## What works

### Accounts and sign-in

- **Sign-up:** email, name and password. The password must be at least 10 characters (`PASSWORD_MIN_LENGTH`). The reply is the same whether or not the email already has an account, so the form cannot be used to find out who is registered.
- **Email verification:** a link valid for 48 hours. An account cannot sign in until it is verified (`REQUIRE_EMAIL_VERIFICATION`). The sign-in page offers to send the link again.
- **Password reset:** "Forgot your password?" sends a link valid for 60 minutes. Each link works once. A reset signs the account out everywhere.
- **Sessions:** an HttpOnly cookie, kept 14 days (`SESSION_DAYS`), marked Secure when the site runs on HTTPS. Signing out ends the session on the server.
- **Passwords** are stored as Argon2id hashes, never as text.
- **Settings page:** each user can change their name, interface language and password.
- **Roles:** Master Admin and User. A User sees only their own manuscripts, reviews and reports, as before. The Master Admin pages and API refuse a User.
- **First admin:** created on the server with `python -m app.cli create-admin you@example.org --set-password` (or `make admin EMAIL=...`). There is no way to become an admin from the web pages.
- **Rate limits** (all editable in `backend/.env`):

| Action | Default limit |
|---|---|
| Sign-in attempts | 10 per 15 minutes |
| Sign-ups | 5 per hour |
| Verification and reset emails | 5 per hour |
| Manuscript uploads | 20 per hour |
| Reviews with AI | 10 per hour |

  They count per IP address and, where it applies, per account. In production they are kept in Redis, so all API processes share them.
- **Other protection:** requests that change data are refused when they come from another website (an Origin check), security headers are set on every answer, and the API refuses to start in production without an encryption key or with the development sign-in switched on. It also refuses to start when the encryption key is malformed, instead of failing later at the first upload.
- **Emails** go through the SMTP server in `backend/.env`. When none is set, each email is saved as a file in the `outbox` folder, so nothing is lost on a test server. Emails follow the user's interface language.
- **Guideline-change emails (Section 6.5):** when a journal's guidelines change, users who reviewed against that journal in the last 90 days now get an email as well as the dashboard notice, listing the requirements that changed. Each user can switch these emails off on the Settings page.

### Master Admin pages

Eight tabs under **Admin**:

1. **Overview:** number of users, reviews this month, AI cost this month, manuscripts stored, and a system status list (contact email, mail server, shared profiles). When AI prices are not set it says "Not provided" for cost, never a guess.
2. **Users:** search; change role; disable or enable an account; send a reset link; set a monthly AI limit in US dollars. Last sign-in date for each user. An admin cannot remove their own admin role or disable themselves.
3. **Usage and costs:** reviews, words checked and AI cost by user and by month, with tokens per AI module. Usage metadata only: the page has no way to open a manuscript, a report or an issue quote.
4. **Profile library:** the shared journal profiles with their last verified date, a warning when older than 12 months, "Stop sharing", and "Refresh all now".
5. **Indexing lists:** upload the Master Journal List, the SCImago file and the Scopus discontinued titles list. Each upload shows the row count and the date, and the previous file is kept until the new one is read without errors.
6. **Settings and keys:** system name, contact email, API keys (OpenAlex, Elsevier, Clarivate, Anthropic, OpenAI, Gemini), AI model, effort and token limit, AI prices, retention days, journals per review, refresh interval. Values saved here take priority over `.env`; Clear returns to the `.env` value. Keys are stored encrypted, are never shown again, and the audit log records that a key changed but not the key.
7. **Configuration:** edit the YAML files (rubrics, phrase lists, heading dictionaries, score weights, method checklists and the rest) in the browser. A file that does not parse, or that fails its check, is refused with the line number, and nothing is saved. Every save keeps the previous version, which can be opened from the history list.
8. **Audit log:** sign-ins, failed sign-ins, password changes, role changes, setting changes, configuration saves, uploads of indexing lists and command-line admin actions, with time, account and IP address.

### Monthly AI limits

- Set per user on the Users tab. Empty means no limit.
- Checked when a review starts its AI stage. When the user has reached the limit, the AI modules show "Monthly AI limit reached" and the rule-based and database checks still run, so the report is still produced.
- **The limit works only when the AI prices are set** (Settings and keys, or `AI_PRICE_*` in `.env`). Without prices the system cannot estimate cost, so it cannot tell when a limit is reached. The Overview tab says when prices are missing.

### Interface languages

- Every page, button, message and email exists in English and Bahasa Melayu. A test checks that both files have the same keys, that every key the code uses exists, and that the interface text has no em dashes.
- **Adding a language** needs no code change: add `frontend/messages/<code>.json` and one line in `frontend/messages/locales.json`, and `backend/app/i18n/<code>.json` for report text and emails. Two limits:
  - Arabic needs right-to-left page layout, which is not built.
  - The PDF report uses the DejaVu fonts. ⚠ VERIFY: as far as I know they do not cover Chinese characters or Tamil script, so a PDF report in Mandarin or Tamil would need another font.
- Heading dictionaries, phrase lists and rubric texts for checking a manuscript written in a third language are a separate job. That belongs to Phase 7 ("more UI languages"), which needs your go-ahead.

### Deployment

- `docker/docker-compose.yml` runs nine services: nginx, web, api, worker, beat (the scheduler), db (PostgreSQL 16), redis, plus certbot and GROBID, which start only when asked for.
- Only nginx publishes ports. It serves HTTPS (TLS 1.2 and 1.3, HSTS), sends `/api/` to the API and everything else to the web server, and allows uploads up to 64 MB.
- Until a certificate exists, nginx answers on HTTP with a short "HTTPS is being set up" page and serves the Let's Encrypt check. After the certificate is issued, a restart switches it to HTTPS.
- The API runs the database migrations each time it starts.
- `docker/backup.sh` writes a database dump and archives of the manuscript storage and the edited configuration, and deletes backups older than `KEEP_DAYS` (default 7).
- `docs/deployment.md` is the step-by-step server guide: firewall, Docker, DNS, configuration, certificate, first admin, renewal, backups, restore, upgrades, a security checklist and troubleshooting.

## Tests

- **Backend suite:** 576 passed, 1 skipped. The skipped test is the slot for planted errors in modules from later phases; none are left. Ruff lint passes. The planted-error summary (`backend/tests/reports/detection_summary.md`) still detects 45 of 45. The new files are:
  - `tests/test_auth.py`: sign-up, verification, sign-in, sign-out, password reset and change, sessions, roles, rate limits, the Origin check, and the production start-up refusals (25 test functions);
  - `tests/test_admin.py`: every admin endpoint, that a User is refused, that usage pages hold no manuscript content, settings priority over `.env`, encrypted keys, configuration validation and history, the audit log, and guideline-change emails (13);
  - `tests/test_security.py`: upload checks and headers (7);
  - `tests/test_frontend_messages.py`: the interface language files (5).
  With parameters these give 64 test cases.
- **Web interface:** type check, formatting check and production build pass.
- **Browser walkthrough** (Playwright, desktop and phone): sign-up with a weak password refused, sign-up, sign-in refused before verification, verification through the emailed link, sign-in, settings, forgot and reset password, a User refused on the admin page, all eight admin tabs, a broken YAML file refused with its line number, the Malay overview, and the phone layouts. No browser errors and no horizontal overflow.
- **nginx:** both configurations pass `nginx -t`. A live test with a throwaway certificate returned HTTP/2 200 with the security headers, 401 from the API for a signed-out request, 403 for a cross-site POST, a 301 redirect from HTTP to HTTPS, and showed that a forged `X-Forwarded-For` header does not change the IP address the API records (so the rate limits cannot be dodged that way).
- **Compose file:** `docker compose config` passes for all profiles, and a missing database password stops it with a clear message.
- **Scripts:** `backup.sh` and the nginx start script pass a shell syntax check.

## Screenshots

In `docs/phase-6/screenshots/`:
1. `01` to `08`: sign-in, sign-up with a weak password, sign-up done, sign-in before verification, verified, dashboard, settings, password reset.
2. `10` to `18`: the eight admin tabs, including `16-admin-config-error.png` (a broken YAML file refused).
3. `19-admin-overview-ms.png`: the admin overview in Bahasa Melayu.
4. `30` to `32`: sign-in, admin users and settings on a phone.

The walkthrough used test accounts on `example.org`, and the "Anthropic API key" in `15-admin-settings-and-keys.png` is a dummy value typed by the test.

## Not checked here

- **Docker images were not built.** This environment has no Docker daemon. The Compose file and nginx were checked as described above, but the first real `docker compose up -d --build` will be on your server. ⚠ VERIFY: run it once on a test server before the workshop.
- **No real email was sent.** Emails were written to the outbox folder and the walkthrough followed the links in them. Test your SMTP settings with "Send reset link" after deployment.
- **No live AI, Crossref, OpenAlex, DOAJ or journal-site calls through the system** in this phase, because no contact email and no Anthropic key are set here. See the report for what you need to provide.
- **HawkScan** was not run: no StackHawk API key is set in this environment.

## My own choices (change them if you prefer)

- Argon2id for passwords; 10-character minimum; 14-day sessions; 48-hour verification links; 60-minute reset links.
- Anyone with an email address can sign up. See the options below if you want to restrict this.
- The rate-limit numbers in the table above.
- Backups kept 7 days by default, below the 30-day retention.
- nginx allows uploads up to 64 MB; the API's own limit (`MAX_UPLOAD_MB`) still applies.

## Options I did not add (the prompt does not ask for them)

1. **Restrict sign-up** to email domains you list (for example your university's), or make sign-up invitation-only.
2. **Two-step sign-in** (an authenticator app code) for Master Admin accounts.
3. **Self-service account deletion** for users, in addition to "Delete now" on each manuscript.
Tell me which of these you want.

## Points to check

- **Image versions** in `docker/docker-compose.yml` (PostgreSQL 16, Redis 7, `nginx:stable`, Node 22, Python 3.12, GROBID 0.9.1): ⚠ VERIFY they are still supported when you deploy. The nginx configuration uses `http2 on;`, which needs nginx 1.25.1 or later; `nginx:stable` is newer than that today, but check.
- **Server size** in `docs/deployment.md` is an estimate. ⚠ VERIFY under real load.
- **Docker installation and certbot steps** follow the official instructions as I know them. ⚠ VERIFY against the current pages on the day.
- **Malay text:** the new Bahasa Melayu text for accounts, admin pages and emails needs a native speaker to read it.
