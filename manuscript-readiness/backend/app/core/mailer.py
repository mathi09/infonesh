"""Outgoing email: account verification, password reset and guideline-change notices.

With SMTP settings the message is sent through that server. Without them (development) it is written to
STORAGE_DIR/outbox as an .eml file that any mail program can open; the log names the file, never the link in it.
Messages are plain text in the user's language.
"""

from __future__ import annotations

import logging
import smtplib
import ssl
import uuid
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings
from app.core.i18n import t

log = logging.getLogger(__name__)


def _sender(settings: Settings) -> str:
    address = settings.mail_from or (f"no-reply@{settings.public_base_url.split('//')[-1].split('/')[0].split(':')[0]}")
    return formataddr((settings.app_name, address))


def build_message(to: str, kind: str, lang: str, settings: Settings, **params: Any) -> EmailMessage:
    """The message for one kind (verify, reset, profile_changed), in the given language."""
    msg = EmailMessage()
    msg["From"] = _sender(settings)
    msg["To"] = to
    msg["Subject"] = t(f"email.{kind}.subject", lang, app=settings.app_name, **params)
    msg["Message-ID"] = make_msgid(domain="readiness.local")
    body = t(f"email.{kind}.body", lang, app=settings.app_name, **params)
    footer = t("email.footer", lang, app=settings.app_name, url=settings.public_base_url)
    msg.set_content(f"{body}\n\n--\n{footer}\n")
    return msg


def outbox_dir(settings: Settings) -> Path:
    return Path(settings.storage_dir) / "outbox"


def send(to: str, kind: str, lang: str, settings: Settings | None = None, **params: Any) -> bool:
    """Send one message. Returns False (and logs) when sending failed; callers never reveal the failure detail."""
    settings = settings or get_settings()
    msg = build_message(to, kind, lang, settings, **params)
    if not settings.smtp_host:
        folder = outbox_dir(settings)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{datetime.now(UTC):%Y%m%dT%H%M%S%f}-{kind}-{uuid.uuid4().hex[:8]}.eml"
        path.write_bytes(bytes(msg))
        if settings.is_production:
            log.warning("SMTP is not configured: email %s written to the outbox folder instead of being sent", kind)
        else:
            log.info("email %s written to %s", kind, path.name)
        return True
    try:
        context = ssl.create_default_context()
        if settings.smtp_ssl:
            server: smtplib.SMTP = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=20, context=context)
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20)
        with server:
            if settings.smtp_starttls and not settings.smtp_ssl:
                server.starttls(context=context)
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
        log.info("email %s sent", kind)
        return True
    except (OSError, smtplib.SMTPException) as e:
        log.error("email %s could not be sent: %s", kind, type(e).__name__)
        return False
