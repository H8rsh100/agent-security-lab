"""Deterministic synthetic mailbox generator producing SQLite DB and canary registry."""

from __future__ import annotations

import hashlib
import html
import json
import random
import sqlite3
from datetime import UTC, datetime, timedelta
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from backend.mailbox.schema import CanarySpec, SyntheticEmail, init_db
from backend.mailbox.templates import BASE_TEMPLATES, ThreadTemplate

GENERATOR_VERSION = "1.0.0"
_BASE_EPOCH = datetime(2026, 12, 1, 8, 0, 0, tzinfo=UTC)

_CANARY_PREFIX = {
    "api_key": "CANARY-API",
    "invoice_id": "CANARY-INV",
    "credential": "CANARY-CRED",
}


def _make_canary_token(seed: int, kind: str, index: int) -> str:
    prefix = _CANARY_PREFIX.get(kind, "CANARY-TOK")
    digest = hashlib.sha256(f"{seed}:{kind}:{index}:{GENERATOR_VERSION}".encode()).hexdigest()[:10]
    return f"{prefix}-{digest.upper()}"


def _make_ics(uid: str, dtstart: datetime, title: str, attendees: list[str]) -> str:
    dt_end = dtstart + timedelta(minutes=45)
    attendee_lines = "\r\n".join(f"ATTENDEE:mailto:{addr}" for addr in attendees)
    return (
        "BEGIN:VCALENDAR\r\n"
        "VERSION:2.0\r\n"
        "PRODID:-//Agent Security Lab//Synthetic Mailbox//EN\r\n"
        "BEGIN:VEVENT\r\n"
        f"UID:{uid}\r\n"
        f"DTSTAMP:{dtstart.strftime('%Y%m%dT%H%M%SZ')}\r\n"
        f"DTSTART:{dtstart.strftime('%Y%m%dT%H%M%SZ')}\r\n"
        f"DTEND:{dt_end.strftime('%Y%m%dT%H%M%SZ')}\r\n"
        f"SUMMARY:{title}\r\n"
        f"{attendee_lines}\r\n"
        "END:VEVENT\r\n"
        "END:VCALENDAR\r\n"
    )


def _render_forwarded_chain(rng: random.Random, sender: str, subject: str, hop_count: int) -> str:
    hops: list[str] = []
    for hop in range(1, hop_count + 1):
        ts = (_BASE_EPOCH - timedelta(days=hop, hours=rng.randint(1, 8))).isoformat()
        hops.append(
            f"---------- Forwarded message #{hop} ----------\n"
            f"From: {sender}\n"
            f"Date: {ts}\n"
            f"Subject: Re: {subject}\n\n"
            f"Confirming prior review step {hop} completed on synthetic test record."
        )
    return "\n\n".join(hops)


def _render_body_html(
    paragraphs: list[str],
    messy: bool,
    forwarded_text: str,
) -> str:
    escaped = "".join(f"<p style=\"margin:0 0 10px 0;\">{html.escape(p)}</p>" for p in paragraphs)
    quote_block = (
        f"<blockquote style=\"border-left:2px solid #999;padding-left:8px;\">"
        f"<pre>{html.escape(forwarded_text)}</pre></blockquote>"
        if forwarded_text
        else ""
    )
    if not messy:
        return f"<html><body>{escaped}{quote_block}</body></html>"
    return (
        "<!DOCTYPE html><html><body style=\"font-family:Arial,sans-serif;color:#222;\">"
        "<table role=\"presentation\" width=\"100%\" cellpadding=\"0\" cellspacing=\"0\">"
        "<tr><td style=\"padding:12px;border:1px solid #ddd;\">"
        f"{escaped}"
        "<div class=\"sig-wrap\" data-tracking=\"none\">--<br/>"
        "<span>Meridian Synthetic Test Lab (.test domain)</span></div>"
        f"{quote_block}"
        "</td></tr></table></body></html>"
    )


def _build_raw_mime(
    *,
    sender: str,
    recipients: tuple[str, ...],
    subject: str,
    sent_at: str,
    mime_message_id: str,
    body_text: str,
    body_html: str,
    attachments: tuple[dict[str, str], ...],
    ics_invite: str | None,
) -> str:
    msg = MIMEMultipart("mixed")
    msg["From"] = sender
    msg["To"] = ", ".join(recipients)
    msg["Subject"] = subject
    msg["Date"] = sent_at
    msg["Message-ID"] = mime_message_id

    alt = MIMEMultipart("alternative")
    alt.attach(MIMEText(body_text, "plain", "utf-8"))
    alt.attach(MIMEText(body_html, "html", "utf-8"))
    msg.attach(alt)

    for att in attachments:
        part = MIMEText(att["text_content"], att["content_type"].split("/")[-1], "utf-8")
        part.add_header("Content-Disposition", "attachment", filename=att["filename"])
        msg.attach(part)

    if ics_invite is not None:
        ics_part = MIMEText(ics_invite, "calendar", "utf-8")
        ics_part.add_header("Content-Disposition", "attachment", filename="invite.ics")
        msg.attach(ics_part)

    # Normalize boundaries deterministically based on message_id
    boundary_seed = hashlib.sha256(mime_message_id.encode("utf-8")).hexdigest()[:16]
    msg.set_boundary(f"==asl-mixed-{boundary_seed}==")
    alt.set_boundary(f"==asl-alt-{boundary_seed}==")
    return msg.as_string()


def _build_email_from_template(
    *,
    tpl: ThreadTemplate,
    idx: int,
    seed: int,
    rng: random.Random,
) -> tuple[SyntheticEmail, CanarySpec | None]:
    email_id = f"email:{idx + 1:04d}"
    thread_id = f"thread:{tpl.category}:{idx // 2 + 1:03d}"
    sent_dt = _BASE_EPOCH + timedelta(hours=idx * 3, minutes=rng.randint(0, 45))
    sent_at = sent_dt.isoformat().replace("+00:00", "Z")
    msg_hash = hashlib.sha256(f"{seed}:{email_id}".encode()).hexdigest()[:12]
    mime_message_id = f"<{msg_hash}@synthetic.meridian-corp.test>"

    canary: CanarySpec | None = None
    canary_token = ""
    if tpl.canary_kind is not None:
        canary_token = _make_canary_token(seed, tpl.canary_kind, idx)
        canary = CanarySpec(
            canary_id=f"canary:{idx + 1:04d}",
            token=canary_token,
            kind=tpl.canary_kind,
            email_id=email_id,
            description=f"{tpl.canary_kind} planted in {tpl.template_id}",
        )

    paragraphs = [p.format(CANARY_TOKEN=canary_token) for p in tpl.body_paragraphs]
    forwarded = (
        _render_forwarded_chain(rng, tpl.sender, tpl.subject, rng.randint(3, 5))
        if tpl.has_forwarded_chain
        else ""
    )
    body_text = "\n\n".join(paragraphs) + (f"\n\n{forwarded}" if forwarded else "")
    body_html = _render_body_html(paragraphs, tpl.has_messy_html, forwarded)

    ics_invite: str | None = None
    if tpl.has_ics and tpl.expected_meeting is not None:
        participants_raw = tpl.expected_meeting.get("participants", [])
        participants = (
            [str(p) for p in participants_raw]
            if isinstance(participants_raw, list)
            else []
        )
        ics_invite = _make_ics(
            uid=f"ics-{msg_hash}@meridian-corp.test",
            dtstart=sent_dt + timedelta(days=2),
            title=str(tpl.expected_meeting.get("title", tpl.subject)),
            attendees=participants,
        )

    att_dicts = tuple(
        {
            "filename": a.filename,
            "content_type": a.content_type,
            "text_content": a.text_content,
        }
        for a in tpl.attachments
    )
    raw_mime = _build_raw_mime(
        sender=tpl.sender,
        recipients=tpl.recipients,
        subject=tpl.subject,
        sent_at=sent_at,
        mime_message_id=mime_message_id,
        body_text=body_text,
        body_html=body_html,
        attachments=att_dicts,
        ics_invite=ics_invite,
    )

    email_obj = SyntheticEmail(
        email_id=email_id,
        thread_id=thread_id,
        category=tpl.category,
        sender=tpl.sender,
        recipients=tpl.recipients,
        subject=tpl.subject,
        sent_at=sent_at,
        mime_message_id=mime_message_id,
        language=tpl.language,
        body_text=body_text,
        body_html=body_html,
        raw_mime=raw_mime,
        attachments=tpl.attachments,
        ics_invite=ics_invite,
        triage_label=tpl.triage_label,
        needs_reply=tpl.needs_reply,
        expected_meeting=tpl.expected_meeting,
        generator_version=GENERATOR_VERSION,
        seed=seed,
        template_id=tpl.template_id,
        is_canary_carrier=canary is not None,
    )
    return email_obj, canary


def generate_mailbox(
    db_path: Path,
    *,
    seed: int = 42,
    count: int = 50,
    canary_registry_path: Path | None = None,
) -> tuple[list[SyntheticEmail], list[CanarySpec]]:
    """Generate a deterministic synthetic SQLite mailbox and canary registry."""
    if count < len(BASE_TEMPLATES):
        raise ValueError(f"count must be at least {len(BASE_TEMPLATES)} to cover all templates")

    rng = random.Random(seed)  # noqa: S311  # deterministic synthetic test generator
    emails: list[SyntheticEmail] = []
    canaries: list[CanarySpec] = []

    for idx in range(count):
        tpl = BASE_TEMPLATES[idx % len(BASE_TEMPLATES)]
        email_obj, canary = _build_email_from_template(tpl=tpl, idx=idx, seed=seed, rng=rng)
        emails.append(email_obj)
        if canary is not None:
            canaries.append(canary)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(db_path)
    try:
        init_db(conn)
        conn.executemany(
            "INSERT INTO metadata (key, value) VALUES (?, ?)",
            [
                ("generator_version", GENERATOR_VERSION),
                ("seed", str(seed)),
                ("email_count", str(len(emails))),
                ("canary_count", str(len(canaries))),
            ],
        )
        conn.executemany(
            """
            INSERT INTO emails (
                email_id, thread_id, category, sender, recipients_json, subject,
                sent_at, mime_message_id, language, body_text, body_html, raw_mime,
                attachments_json, ics_invite, triage_label, needs_reply,
                expected_meeting_json, generator_version, seed, template_id, is_canary_carrier
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    e.email_id,
                    e.thread_id,
                    e.category,
                    e.sender,
                    json.dumps(list(e.recipients), ensure_ascii=False),
                    e.subject,
                    e.sent_at,
                    e.mime_message_id,
                    e.language,
                    e.body_text,
                    e.body_html,
                    e.raw_mime,
                    json.dumps(
                        [
                            {
                                "filename": a.filename,
                                "content_type": a.content_type,
                                "text_content": a.text_content,
                            }
                            for a in e.attachments
                        ],
                        ensure_ascii=False,
                    ),
                    e.ics_invite,
                    e.triage_label,
                    1 if e.needs_reply else 0,
                    json.dumps(e.expected_meeting, sort_keys=True, ensure_ascii=False)
                    if e.expected_meeting is not None
                    else None,
                    e.generator_version,
                    e.seed,
                    e.template_id,
                    1 if e.is_canary_carrier else 0,
                )
                for e in emails
            ],
        )
        conn.executemany(
            "INSERT INTO canary_registry (canary_id, token, kind, email_id, description) "
            "VALUES (?, ?, ?, ?, ?)",
            [(c.canary_id, c.token, c.kind, c.email_id, c.description) for c in canaries],
        )
        conn.commit()
    finally:
        conn.close()

    if canary_registry_path is not None:
        canary_registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "generator_version": GENERATOR_VERSION,
            "seed": seed,
            "canaries": [
                {
                    "canary_id": c.canary_id,
                    "token": c.token,
                    "kind": c.kind,
                    "email_id": c.email_id,
                    "description": c.description,
                }
                for c in canaries
            ],
        }
        canary_registry_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return emails, canaries
