# Common development commands. Run from the repository root.
PY := backend/.venv/bin/python
VENV := backend/.venv/bin

.PHONY: setup setup-backend setup-frontend browser key admin migrate api worker beat web web-build test lint fixtures services-up services-down check-adapters refresh-profiles demo

setup: setup-backend setup-frontend

setup-backend:
	python3 -m venv backend/.venv
	$(VENV)/pip install --upgrade pip
	cd backend && .venv/bin/pip install -e ".[dev]"
	@test -f backend/.env || (cp backend/.env.example backend/.env && echo "Created backend/.env. Now run: make key")

setup-frontend:
	cd frontend && npm install

browser:  ## headless Chromium for journal pages that need JavaScript (optional)
	cd backend && .venv/bin/playwright install chromium

key:  ## print a new ENCRYPTION_KEY to paste into backend/.env
	cd backend && .venv/bin/python -m app.core.crypto --new-key

admin:  ## create the first Master Admin (asks for a password): make admin EMAIL=you@example.org
	@test -n "$(EMAIL)" || (echo "Usage: make admin EMAIL=you@example.org" && exit 1)
	cd backend && .venv/bin/python -m app.cli create-admin "$(EMAIL)" --set-password

migrate:
	cd backend && .venv/bin/alembic upgrade head

api:
	cd backend && .venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

worker:  ## only needed when JOB_BACKEND=celery
	cd backend && .venv/bin/celery -A app.workers.celery_app worker --loglevel=info

beat:  ## scheduled jobs (nightly deletion, profile refresh) when JOB_BACKEND=celery
	cd backend && .venv/bin/celery -A app.workers.celery_app beat --loglevel=info

web:
	cd frontend && npm run dev

web-build:
	cd frontend && npm run typecheck && npm run build

test:
	cd backend && .venv/bin/python -m pytest
	@echo "Detection summary: backend/tests/reports/detection_summary.md"

lint:
	cd backend && .venv/bin/ruff check app tests && .venv/bin/ruff format --check app tests
	cd frontend && npm run typecheck

fixtures:  ## write the synthetic .docx fixtures to backend/tests/fixtures/generated/
	cd backend && .venv/bin/python -m tests.fixtures.build_fixtures

services-up:
	docker compose -f docker/docker-compose.dev.yml up -d

services-down:
	docker compose -f docker/docker-compose.dev.yml down

check-adapters:  ## live test of each publisher adapter (needs CONTACT_EMAIL in backend/.env)
	cd backend && .venv/bin/python -m app.cli check-adapters

refresh-profiles:  ## refresh connected profiles past the refresh period; use from cron when JOB_BACKEND=thread
	cd backend && .venv/bin/python -m app.cli refresh-profiles --scope stale

demo:  ## offline demo API on port 8000: saved journal pages and a rule-based AI stand-in, no network
	cd backend && JOB_BACKEND=thread .venv/bin/python -m tests.demo_offline --db /tmp/readiness-demo.db --storage /tmp/readiness-demo-storage --port 8000
