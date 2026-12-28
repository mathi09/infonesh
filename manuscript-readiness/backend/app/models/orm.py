"""SQLAlchemy tables.

Columns holding manuscript content (file names, parsed text, quotes, message parameters)
are encrypted. Columns the Master Admin may see (Phase 6) hold metadata only.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.db import Base, EncryptedJSON, EncryptedText


def _uuid() -> str:
    return uuid.uuid4().hex


def utcnow() -> datetime:
    """Timezone-aware current time."""
    return datetime.now(UTC)


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    role: Mapped[str] = mapped_column(String(20), default="user")  # user | master_admin
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Phase 4: monthly AI spending limit set by the Master Admin (USD, from the configured prices). None: no limit.
    monthly_ai_limit_usd: Mapped[float | None] = mapped_column(Float, nullable=True)
    # Phase 6: sign-in. The password is stored only as an Argon2id hash.
    password_hash: Mapped[str | None] = mapped_column(String(200), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    locale: Mapped[str] = mapped_column(String(10), default="en")
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    email_notifications: Mapped[bool] = mapped_column(Boolean, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ManuscriptRecord(Base):
    __tablename__ = "manuscripts"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    version_group_id: Mapped[str] = mapped_column(String(32), index=True)
    version_no: Mapped[int] = mapped_column(Integer, default=1)
    storage_key: Mapped[str | None] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    size_bytes: Mapped[int] = mapped_column(Integer)
    filename: Mapped[str] = mapped_column(EncryptedText)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    language: Mapped[str] = mapped_column(String(8), default="en")
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    section_overrides: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)


class ManuscriptParse(Base):
    __tablename__ = "manuscript_parses"
    manuscript_id: Mapped[str] = mapped_column(ForeignKey("manuscripts.id", ondelete="CASCADE"), primary_key=True)
    parser_version: Mapped[str] = mapped_column(String(20))
    data: Mapped[Any] = mapped_column(EncryptedJSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PriorPaper(Base):
    """One of the user's earlier papers, kept until the user deletes it (A14 overlap)."""

    __tablename__ = "prior_papers"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    label: Mapped[str] = mapped_column(EncryptedText)
    sentences: Mapped[Any] = mapped_column(EncryptedJSON)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class JournalProfileRecord(Base):
    __tablename__ = "journal_profiles"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    visibility: Mapped[str] = mapped_column(String(10), default="private")  # private | shared
    journal_name: Mapped[str] = mapped_column(String(500))
    publisher: Mapped[str | None] = mapped_column(String(300))
    issn_print: Mapped[str | None] = mapped_column(String(20))
    issn_online: Mapped[str | None] = mapped_column(String(20))
    current_version_id: Mapped[str | None] = mapped_column(String(32))
    last_verified_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Journal connector (Phase 2)
    openalex_id: Mapped[str | None] = mapped_column(String(40))
    homepage_url: Mapped[str | None] = mapped_column(Text)
    connector_status: Mapped[str] = mapped_column(
        String(30), default="manual"
    )  # pending|manual|connected|partial|not_accessible|pasted|template
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guidelines_hash: Mapped[str | None] = mapped_column(String(64))
    versions: Mapped[list[JournalProfileVersion]] = relationship(back_populates="profile")


class JournalProfileVersion(Base):
    __tablename__ = "journal_profile_versions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("journal_profiles.id"), index=True)
    version_no: Mapped[int] = mapped_column(Integer)
    data: Mapped[Any] = mapped_column(JSON)
    created_by: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    change_note: Mapped[str | None] = mapped_column(Text)
    profile: Mapped[JournalProfileRecord] = relationship(back_populates="versions")


class ReviewRun(Base):
    __tablename__ = "review_runs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    manuscript_id: Mapped[str] = mapped_column(ForeignKey("manuscripts.id"), index=True)
    article_type: Mapped[str] = mapped_column(String(30))
    report_language: Mapped[str] = mapped_column(String(8))
    manuscript_language: Mapped[str] = mapped_column(String(8))
    author_names: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|done|failed
    config_hash: Mapped[str | None] = mapped_column(String(32))
    error_key: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    content_purged: Mapped[bool] = mapped_column(Boolean, default=False)
    # Phase 3: reference verification results (ReferenceVerification), encrypted: they describe the manuscript.
    reference_checks: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    # Phase 4: AI review output that is not an issue (Golden Thread, contribution, simulated reviews, discarded
    # findings, module statuses), encrypted.
    ai_review: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    # Phase 7: batch review. The label the supervisor gave this manuscript (for example a student's name) is
    # encrypted and removed with the manuscript's content.
    batch_id: Mapped[str | None] = mapped_column(ForeignKey("review_batches.id"), index=True, nullable=True)
    batch_label: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    batch_position: Mapped[int | None] = mapped_column(Integer, nullable=True)


class ReviewBatch(Base):
    """Phase 7: several manuscripts reviewed against the same journals and compared (batch review for supervisors)."""

    __tablename__ = "review_batches"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    # The batch name can name a class or a student, so it is encrypted and cleared when its manuscripts are gone.
    name: Mapped[str | None] = mapped_column(EncryptedText, nullable=True)
    report_language: Mapped[str] = mapped_column(String(8))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RunTarget(Base):
    __tablename__ = "run_targets"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    run_id: Mapped[str] = mapped_column(ForeignKey("review_runs.id"), index=True)
    profile_version_id: Mapped[str] = mapped_column(ForeignKey("journal_profile_versions.id"))
    position: Mapped[int] = mapped_column(Integer, default=0)
    overall_score: Mapped[float | None] = mapped_column(Float)
    category_scores: Mapped[Any] = mapped_column(JSON, nullable=True)
    compliance: Mapped[Any] = mapped_column(JSON, nullable=True)
    reference_stats: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    structure_summary: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    journal_fit: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)  # Phase 4: C10 for this journal
    # Phase 5: pre-submission checklist. What was found in the manuscript (encrypted: it quotes the text), and
    # what the user ticked or noted for each item.
    checklist: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    checklist_state: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)


class ModuleProgress(Base):
    __tablename__ = "module_progress"
    run_id: Mapped[str] = mapped_column(ForeignKey("review_runs.id"), primary_key=True)
    module_code: Mapped[str] = mapped_column(String(10), primary_key=True)
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|done|failed|not_available
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_key: Mapped[str | None] = mapped_column(String(100))
    issue_count: Mapped[int] = mapped_column(Integer, default=0)
    # For long steps (reference lookups): items finished so far and items in total.
    progress_done: Mapped[int | None] = mapped_column(Integer)
    progress_total: Mapped[int | None] = mapped_column(Integer)


class IssueRecord(Base):
    __tablename__ = "issues"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    run_id: Mapped[str] = mapped_column(ForeignKey("review_runs.id"), index=True)
    target_id: Mapped[str | None] = mapped_column(ForeignKey("run_targets.id"), index=True)
    module: Mapped[str] = mapped_column(String(10))
    rule_code: Mapped[str] = mapped_column(String(80))
    evidence_type: Mapped[str] = mapped_column(String(10))
    severity: Mapped[str] = mapped_column(String(12))
    certainty: Mapped[str] = mapped_column(String(12))
    category: Mapped[str | None] = mapped_column(String(40))
    section: Mapped[str | None] = mapped_column(String(40))
    paragraph_index: Mapped[int | None] = mapped_column(Integer)
    char_start: Mapped[int | None] = mapped_column(Integer)
    char_end: Mapped[int | None] = mapped_column(Integer)
    quote: Mapped[str | None] = mapped_column(EncryptedText)
    page: Mapped[int | None] = mapped_column(Integer)  # Phase 7: page of a PDF manuscript
    message_key: Mapped[str] = mapped_column(String(120))
    params: Mapped[Any] = mapped_column(EncryptedJSON, nullable=True)
    status: Mapped[str] = mapped_column(String(10), default="Open")
    ignore_reason: Mapped[str | None] = mapped_column(EncryptedText)
    profile_field: Mapped[str | None] = mapped_column(String(80))
    profile_provenance: Mapped[Any] = mapped_column(JSON, nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(40))
    fingerprint: Mapped[str] = mapped_column(String(32), index=True)


class UsageEvent(Base):
    """Metadata only: what the Master Admin is allowed to see."""

    __tablename__ = "usage_events"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    run_id: Mapped[str | None] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(40))
    word_count: Mapped[int | None] = mapped_column(Integer)
    ai_cost_usd: Mapped[float | None] = mapped_column(Float)
    module: Mapped[str | None] = mapped_column(String(40))
    model: Mapped[str | None] = mapped_column(String(80))
    prompt_version: Mapped[str | None] = mapped_column(String(60))
    tokens_in: Mapped[int | None] = mapped_column(Integer)
    tokens_out: Mapped[int | None] = mapped_column(Integer)
    error_key: Mapped[str | None] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class FetchedPage(Base):
    """A public page or document fetched for a journal profile (guidelines are public, so not encrypted)."""

    __tablename__ = "fetched_pages"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str | None] = mapped_column(ForeignKey("journal_profiles.id"), index=True)
    job_id: Mapped[str | None] = mapped_column(String(32), index=True)
    url: Mapped[str] = mapped_column(Text)
    final_url: Mapped[str | None] = mapped_column(Text)
    page_type: Mapped[str] = mapped_column(String(30))  # author_guidelines|aims_scope|policy|homepage|linked_document|manual
    found_by: Mapped[str] = mapped_column(String(40))  # doaj|adapter:<id>|crawler|manual_paste|manual_upload|browser
    access_status: Mapped[str] = mapped_column(String(20))
    http_status: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(String(60))
    content_type: Mapped[str | None] = mapped_column(String(100))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    title: Mapped[str | None] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    raw_key: Mapped[str | None] = mapped_column(String(200))


class ApiCacheEntry(Base):
    """Cached bibliographic API responses (metadata only), so repeated searches do not query again."""

    __tablename__ = "api_cache"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    http_status: Mapped[int | None] = mapped_column(Integer)
    body: Mapped[Any] = mapped_column(JSON, nullable=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class IndexingList(Base):
    """A list file uploaded by the Master Admin (SJR, Master Journal List, discontinued titles, ...)."""

    __tablename__ = "indexing_lists"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    list_type: Mapped[str] = mapped_column(String(40), index=True)
    file_name: Mapped[str] = mapped_column(String(300))
    source_note: Mapped[str | None] = mapped_column(Text)
    file_date: Mapped[date | None] = mapped_column(Date)
    loaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    loaded_by: Mapped[str | None] = mapped_column(String(32))
    row_count: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class IndexingListEntry(Base):
    __tablename__ = "indexing_list_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    list_id: Mapped[str] = mapped_column(ForeignKey("indexing_lists.id", ondelete="CASCADE"), index=True)
    issn: Mapped[str] = mapped_column(String(9), index=True)
    title: Mapped[str | None] = mapped_column(Text)
    data: Mapped[Any] = mapped_column(JSON, nullable=True)


class ConnectorJob(Base):
    """Building or refreshing one journal profile from official sources."""

    __tablename__ = "connector_jobs"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("journal_profiles.id"), index=True)
    user_id: Mapped[str | None] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(20), default="connect")  # connect | refresh | manual
    status: Mapped[str] = mapped_column(String(20), default="queued")  # queued|running|done|failed
    steps: Mapped[Any] = mapped_column(JSON, nullable=True)
    outcome: Mapped[str | None] = mapped_column(String(30))
    error_key: Mapped[str | None] = mapped_column(String(100))
    manual_text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProfileChange(Base):
    """Requirements that changed when a journal's guidelines changed."""

    __tablename__ = "profile_changes"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    profile_id: Mapped[str] = mapped_column(ForeignKey("journal_profiles.id"), index=True)
    from_version_id: Mapped[str | None] = mapped_column(String(32))
    to_version_id: Mapped[str] = mapped_column(String(32))
    changes: Mapped[Any] = mapped_column(JSON)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Notification(Base):
    """In-app notice (for example: a journal you reviewed against changed its guidelines)."""

    __tablename__ = "notifications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(40))
    params: Mapped[Any] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RefreshReport(Base):
    """Result of the scheduled refresh of shared profiles."""

    __tablename__ = "refresh_reports"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    results: Mapped[Any] = mapped_column(JSON, nullable=True)


# ---------------------------------------------------------------------------------------------- Phase 6: accounts


class UserSession(Base):
    """A signed-in browser. Only a SHA-256 hash of the cookie value is stored."""

    __tablename__ = "user_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthToken(Base):
    """One-time token for email verification or password reset. Only its hash is stored."""

    __tablename__ = "auth_tokens"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    purpose: Mapped[str] = mapped_column(String(20))  # verify_email | reset_password
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditLog(Base):
    """Admin actions (and sign-in events), for accountability. Never holds manuscript content or secrets."""

    __tablename__ = "audit_log"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=_uuid)
    actor_id: Mapped[str | None] = mapped_column(String(32), index=True)
    actor_email: Mapped[str | None] = mapped_column(String(320))
    action: Mapped[str] = mapped_column(String(60), index=True)
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[Any] = mapped_column(JSON, nullable=True)
    ip: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)


class SystemSetting(Base):
    """A setting entered on the Admin page (API keys, contact email, AI model and prices). Values are encrypted.

    A value here takes priority over the same setting in .env; clearing it falls back to .env.
    """

    __tablename__ = "system_settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(EncryptedText)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_by: Mapped[str | None] = mapped_column(String(32))
