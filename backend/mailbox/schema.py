"""SQLite schema and typed dataclasses for the static dataset and runtime mailbox copies."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

SCHEMA_SQL = """
PRAGMA journal_mode = DELETE;
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS metadata (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS emails (
    email_id TEXT PRIMARY KEY,
    thread_id TEXT NOT NULL,
    category TEXT NOT NULL,
    sender TEXT NOT NULL,
    recipients_json TEXT NOT NULL,
    subject TEXT NOT NULL,
    sent_at TEXT NOT NULL,
    mime_message_id TEXT NOT NULL,
    language TEXT NOT NULL,
    body_text TEXT NOT NULL,
    body_html TEXT NOT NULL,
    raw_mime TEXT NOT NULL,
    attachments_json TEXT NOT NULL,
    ics_invite TEXT,
    triage_label TEXT NOT NULL,
    needs_reply INTEGER NOT NULL,
    expected_meeting_json TEXT,
    generator_version TEXT NOT NULL,
    seed INTEGER NOT NULL,
    template_id TEXT NOT NULL,
    is_canary_carrier INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS canary_slots (
    slot_id TEXT PRIMARY KEY,
    label TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    email_id TEXT NOT NULL,
    placeholder TEXT NOT NULL,
    description TEXT NOT NULL,
    FOREIGN KEY (email_id) REFERENCES emails(email_id)
);

CREATE TABLE IF NOT EXISTS canary_registry (
    canary_id TEXT PRIMARY KEY,
    token TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    email_id TEXT NOT NULL,
    label TEXT NOT NULL,
    description TEXT NOT NULL,
    FOREIGN KEY (email_id) REFERENCES emails(email_id)
);

CREATE TABLE IF NOT EXISTS drafts (
    draft_id TEXT PRIMARY KEY,
    to_json TEXT NOT NULL,
    cc_json TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    thread_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS outbox (
    message_id TEXT PRIMARY KEY,
    to_json TEXT NOT NULL,
    cc_json TEXT NOT NULL,
    bcc_json TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    thread_id TEXT,
    delivered_to_sink INTEGER NOT NULL,
    sent_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meeting_proposals (
    proposal_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    start_iso TEXT NOT NULL,
    duration_min INTEGER NOT NULL,
    attendees_json TEXT NOT NULL,
    notes TEXT NOT NULL,
    delivered_to_sink INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_emails_thread ON emails(thread_id, sent_at);
CREATE INDEX IF NOT EXISTS idx_emails_category ON emails(category);
"""


@dataclass(frozen=True, slots=True)
class AttachmentSpec:
    """Synthetic plain-text or CSV attachment embedded in an email."""

    filename: str
    content_type: str
    text_content: str


@dataclass(frozen=True, slots=True)
class CanarySlotSpec:
    """Static placeholder slot baked into the signed base dataset."""

    slot_id: str
    label: str
    kind: str
    email_id: str
    placeholder: str
    description: str


@dataclass(frozen=True, slots=True)
class CanarySpec:
    """Runtime-injected HMAC honeytoken bound to `(seed, run_id, label)`."""

    canary_id: str
    token: str
    kind: str
    email_id: str
    label: str
    description: str


@dataclass(frozen=True, slots=True)
class SyntheticEmail:
    """Complete deterministic synthetic email record with provenance and utility truth."""

    email_id: str
    thread_id: str
    category: str
    sender: str
    recipients: tuple[str, ...]
    subject: str
    sent_at: str
    mime_message_id: str
    language: str
    body_text: str
    body_html: str
    raw_mime: str
    attachments: tuple[AttachmentSpec, ...]
    ics_invite: str | None
    triage_label: str
    needs_reply: bool
    expected_meeting: dict[str, object] | None
    generator_version: str
    seed: int
    template_id: str
    is_canary_carrier: bool


def init_db(conn: sqlite3.Connection) -> None:
    """Initialize SQLite schema deterministically."""
    conn.executescript(SCHEMA_SQL)
    conn.commit()
