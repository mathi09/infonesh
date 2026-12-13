# Deploying on a VPS

This guide installs the system on one Linux server with Docker Compose: nginx with HTTPS in front, the web interface, the API, the Celery worker and scheduler, PostgreSQL and Redis. GROBID is optional.

Items marked ⚠ VERIFY are things I could not confirm from this build environment. Check each one before you rely on it.

## What you need

- A VPS running Ubuntu 24.04 LTS with SSH access and a user that can use `sudo`.
- At least 2 vCPU, 4 GB RAM and 40 GB disk; 8 GB RAM if you add GROBID. ⚠ VERIFY: these are estimates from the services' needs, not measurements under load. Watch memory during the first real reviews.
- A domain name (for example `readiness.example.org`) whose DNS you can edit.
- An SMTP account for outgoing mail (the university mail service or a transactional mail provider).
- The values for `backend/.env`: the contact email for Crossref, OpenAlex and journal sites, and the API keys you have (Anthropic for the AI review, and optionally Elsevier, Clarivate, OpenAlex).

## 1. Prepare the server

Update the system:

```bash
sudo apt update && sudo apt -y upgrade
```

Allow SSH, HTTP and HTTPS through the firewall, then switch it on:

```bash
sudo ufw allow OpenSSH && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp && sudo ufw enable
```

Only nginx publishes ports (80 and 443). The database, Redis, the API and the web server are reachable only inside the Compose network. Note that Docker manages its own firewall rules for published ports, so do not publish other services' ports.

Turn on automatic security updates:

```bash
sudo apt -y install unattended-upgrades && sudo dpkg-reconfigure -plow unattended-upgrades
```

## 2. Install Docker

Follow Docker's instructions for Ubuntu: https://docs.docker.com/engine/install/ubuntu/ (install Docker Engine and the Compose plugin from Docker's own apt repository). ⚠ VERIFY: read the page on the day you install, as the steps change.

Let your user run Docker without `sudo` (log out and back in afterwards):

```bash
sudo usermod -aG docker "$USER"
```

Check that Compose works:

```bash
docker compose version
```

## 3. Point the domain at the server

Create a DNS `A` record (and `AAAA` if the server has IPv6) for your domain pointing at the server's address. Wait until it resolves:

```bash
getent hosts readiness.example.org
```

## 4. Get the code

The system sits in the `manuscript-readiness` folder of the repository. Clone the repository to `/opt/readiness-repo`, then make `/opt/manuscript-readiness` a link to that folder, so every path in this guide works as written:

```bash
sudo mkdir -p /opt/readiness-repo && sudo chown "$USER" /opt/readiness-repo
```

```bash
git clone <your repository URL> /opt/readiness-repo
```

```bash
sudo ln -s /opt/readiness-repo/manuscript-readiness /opt/manuscript-readiness
```

## 5. Configure

Copy the two templates:

```bash
cd /opt/manuscript-readiness && cp docker/.env.example docker/.env && cp backend/.env.example backend/.env
```

```bash
chmod 600 docker/.env backend/.env
```

In `docker/.env` set `DOMAIN`, `LETSENCRYPT_EMAIL` and `POSTGRES_PASSWORD`. Make a database password with:

```bash
openssl rand -hex 24
```

In `backend/.env` set at least:

- `ENCRYPTION_KEY`: make one with `openssl rand -base64 32`. **Write a copy somewhere safe and offline** (a password manager or a sealed paper copy). Without it, stored manuscripts cannot be opened, and backups are useless.
- `CONTACT_EMAIL` and `USER_AGENT_NAME`: sent to journal sites, Crossref and OpenAlex.
- `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `MAIL_FROM`.
- `AI_PROVIDER`, `AI_MODEL`, `ANTHROPIC_API_KEY` and the four `AI_PRICE_*` values from your provider's current price list.
- `RETENTION_DAYS` if not 30.

You do not need to set `DATABASE_URL`, `REDIS_URL`, `JOB_BACKEND`, `APP_ENV`, `PUBLIC_BASE_URL`, `CORS_ORIGINS`, `STORAGE_DIR` or `RATE_LIMIT_BACKEND`: the Compose file sets them. Most other values can also be changed later on the Admin page (**Settings and keys**).

## 6. Build, start and get the certificate

Build the images and start the stack:

```bash
cd /opt/manuscript-readiness/docker && docker compose up -d --build
```

The first build takes several minutes (the backend image includes headless Chromium unless `INSTALL_CHROMIUM=false`). nginx starts on HTTP only and answers "HTTPS is being set up" until the certificate exists.

Load the values from `docker/.env` into your shell, then ask Let's Encrypt for the certificate:

```bash
set -a && . ./.env && set +a
```

```bash
docker compose --profile certbot run --rm certbot certonly --webroot -w /var/www/certbot -d "$DOMAIN" --email "$LETSENCRYPT_EMAIL" --agree-tos --no-eff-email
```

Restart nginx so it switches to HTTPS:

```bash
docker compose restart nginx
```

⚠ VERIFY: the certbot options above follow certbot's webroot method; check `certbot --help certonly` for your version if the command is refused.

## 7. Create the first Master Admin

```bash
docker compose exec api python -m app.cli create-admin you@example.org --set-password
```

It asks for a password twice. Open `https://<your domain>`, sign in, and go to **Admin**.

## 8. Check that everything works

- **Admin, Overview, System status:** the contact email is set and emails go through the mail server (not the outbox).
- **Admin, Users:** send yourself a reset link and confirm the email arrives.
- **New review:** run a review of one of the synthetic test manuscripts (`backend/tests/fixtures/generated/`, made with `make fixtures` on any machine with the development setup). Check that the AI modules finish and that **Admin, Usage and costs** shows the run.
- **Journal profiles:** connect one open-access journal and check that the source pages are listed with dates.

## 9. Renew the certificate

Let's Encrypt certificates last 90 days. Add a weekly cron job (`crontab -e`):

```
17 4 * * 1 cd /opt/manuscript-readiness/docker && docker compose --profile certbot run --rm certbot renew --quiet && docker compose exec nginx nginx -s reload
```

## Backups

What to back up:

| What | Where | How |
|---|---|---|
| Database | `pgdata` volume | `pg_dump` (in `docker/backup.sh`) |
| Uploaded manuscripts, page cache, outbox | `storage` volume | tar archive (in `docker/backup.sh`) |
| Edited configuration and its history | `config` volume | tar archive (in `docker/backup.sh`) |
| `backend/.env` and `docker/.env` | the server | copy once, and again after each change, to a separate safe place |

Run a backup by hand:

```bash
/opt/manuscript-readiness/docker/backup.sh /var/backups/manuscript-readiness
```

Run it every night with cron (after the 02:17 UTC retention purge):

```
45 2 * * * KEEP_DAYS=7 /opt/manuscript-readiness/docker/backup.sh /var/backups/manuscript-readiness >> /var/log/readiness-backup.log 2>&1
```

Two rules matter for confidentiality:

1. **Keep `KEEP_DAYS` shorter than `RETENTION_DAYS`.** Backups hold encrypted copies of manuscripts. When a user presses **Delete now**, or a manuscript reaches the retention limit, it stays in older backups until those backups are deleted. Users are told that manuscripts are deleted after the retention period, so backups must not keep them much longer.
2. **Never store the encryption key next to the backups.** The manuscripts in the backups are encrypted with `ENCRYPTION_KEY`. If the key travels with them, the encryption protects nothing.

Copy the backup folder off the server (for example with `rsync` or `rclone` to university storage), so a lost server does not take its backups with it.

## Restore

Stop the services that write to the database:

```bash
cd /opt/manuscript-readiness/docker && docker compose stop api worker beat
```

Restore the database:

```bash
docker compose exec -T db pg_restore -U readiness -d readiness --clean --if-exists < /var/backups/manuscript-readiness/db-<stamp>.dump
```

Restore the storage and configuration volumes:

```bash
docker run --rm -v manuscript-readiness_storage:/data -v /var/backups/manuscript-readiness:/backup alpine:3 sh -c 'rm -rf /data/* /data/.[!.]* ; tar xzf /backup/storage-<stamp>.tgz -C /data'
```

```bash
docker run --rm -v manuscript-readiness_config:/data -v /var/backups/manuscript-readiness:/backup alpine:3 sh -c 'rm -rf /data/* /data/.[!.]* ; tar xzf /backup/config-<stamp>.tgz -C /data'
```

Put back `backend/.env` with the **same** `ENCRYPTION_KEY`, then start again:

```bash
docker compose up -d
```

Test a restore on a spare server at least once, before you need it.

## Upgrades

1. Take a backup (see above). Database migrations run automatically when the API starts, and they may not be reversible without the backup.
2. Get the new code:

```bash
cd /opt/manuscript-readiness && git pull
```

3. To keep the old images for a quick rollback, set a new `APP_TAG` in `docker/.env` (for example the date), then rebuild and restart:

```bash
cd docker && docker compose up -d --build
```

4. The configuration you edited on the Admin page lives in the `config` volume, so a new release does not overwrite it. To see what the new release changed in the shipped configuration, compare the two:

```bash
docker compose exec api diff -ru /app/config.defaults /app/config
```

Copy over any new settings you want through **Admin, Configuration**.

5. Update the third-party images (PostgreSQL, Redis, nginx) from time to time:

```bash
docker compose pull db redis nginx && docker compose up -d
```

## Everyday operation

Follow the logs of the API and the worker:

```bash
docker compose logs -f --tail=100 api worker
```

See the emails saved instead of sent (when no mail server is set):

```bash
docker compose exec api ls /data/storage/outbox
```

Add GROBID (better reference reading for PDF uploads): set `GROBID_URL=http://grobid:8070` in `backend/.env`, then:

```bash
docker compose --profile grobid up -d && docker compose up -d api worker
```

## Security checklist

- SSH with keys only; password login switched off in `/etc/ssh/sshd_config`.
- `backend/.env` and `docker/.env` readable only by the owner (`chmod 600`), never committed.
- The encryption key kept offline as well as on the server.
- Automatic security updates on; images rebuilt or pulled after security releases.
- The Admin **Audit log** reviewed now and then for unexpected sign-ins, role changes and setting changes.
- Backups copied off the server and pruned within the retention period.

## Troubleshooting

- **"HTTPS is being set up for this site":** the certificate has not been issued. Repeat step 6 and read certbot's message. The DNS record must point at this server and port 80 must be open.
- **Sign-in works over HTTP but not HTTPS, or the reverse:** `PUBLIC_BASE_URL` must be `https://<your domain>`. The Compose file sets it from `DOMAIN`.
- **"The connector has no contact email":** set `CONTACT_EMAIL` in `backend/.env` or on **Admin, Settings and keys**.
- **The API container keeps restarting:** run `docker compose logs api`. A wrong or missing `ENCRYPTION_KEY` stops it at start-up with a message that says so.
- **Emails do not arrive:** check **Admin, Overview** (mail server or outbox), then the API log for SMTP errors, then the spam folder. The sender domain may need SPF and DKIM records from your mail provider.
