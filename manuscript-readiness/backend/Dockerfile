# Backend image: API, Celery worker and Celery beat all run from this image (docker/docker-compose.yml).
# Build context: backend/. backend/.env is excluded by .dockerignore and passed at run time instead,
# so the encryption key and API keys never end up inside an image layer.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PDF_FONT_DIR=/usr/share/fonts/truetype/dejavu \
    PYTHONPATH=/app

# DejaVu Sans lets the PDF report show Malay and other non-ASCII text.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY pyproject.toml alembic.ini ./
COPY app ./app
# Editable install: the code runs from /app/app, next to prompts/ and config/, which it finds by path.
RUN pip install -e .

# Headless Chromium is used only for journal pages that show nothing without JavaScript.
# Build with --build-arg INSTALL_CHROMIUM=false (and set RENDER_JS_PAGES=false) for a smaller image.
ARG INSTALL_CHROMIUM=true
RUN if [ "$INSTALL_CHROMIUM" = "true" ]; then python -m playwright install --with-deps chromium; fi

COPY alembic ./alembic
COPY prompts ./prompts
COPY config ./config
# A read-only copy of the shipped configuration, so an administrator can compare it with the
# edited configuration kept in the config volume after an upgrade (see docs/deployment.md).
RUN cp -r config config.defaults

RUN useradd --create-home --uid 10001 app \
    && mkdir -p /data/storage \
    && chown -R app:app /data /app/config
USER app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
