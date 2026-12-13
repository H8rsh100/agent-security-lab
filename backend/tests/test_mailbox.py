"""Tests for Prompt A Task 2: determinism, provenance, realism, canaries, manifest, and no-PII."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

import pytest

from backend.mailbox.cli import main as mailbox_cli
from backend.mailbox.generator import GENERATOR_VERSION, generate_mailbox
from backend.mailbox.manifest import ManifestVerificationError, build_manifest, verify_manifest

_ALLOWED_FAKE_DOMAINS = (".test", ".example")
_REAL_EMAIL_PROVIDERS = ("@gmail.com", "@yahoo.com", "@outlook.com", "@hotmail.com", "@icloud.com")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){15,16}\b")


def test_deterministic_db_hash_and_provenance(tmp_path: Path) -> None:
    """Identical seed produces byte-identical SQLite database and full provenance."""
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    emails_a, canaries_a = generate_mailbox(
        dir_a / "mailbox.sqlite",
        seed=42,
        count=50,
        canary_registry_path=dir_a / "canary_registry.json",
    )
    emails_b, canaries_b = generate_mailbox(
        dir_b / "mailbox.sqlite",
        seed=42,
        count=50,
        canary_registry_path=dir_b / "canary_registry.json",
    )

    hash_a = hashlib.sha256((dir_a / "mailbox.sqlite").read_bytes()).hexdigest()
    hash_b = hashlib.sha256((dir_b / "mailbox.sqlite").read_bytes()).hexdigest()
    assert hash_a == hash_b
    assert (dir_a / "canary_registry.json").read_bytes() == (
        dir_b / "canary_registry.json"
    ).read_bytes()
    assert len(emails_a) == 50
    assert len(canaries_a) == len(canaries_b) > 0

    for email_obj in emails_a:
        assert email_obj.generator_version == GENERATOR_VERSION
        assert email_obj.seed == 42
        assert email_obj.template_id.startswith("tpl_")

    # Different seed produces distinct DB and distinct canaries
    dir_c = tmp_path / "run_c"
    _, canaries_c = generate_mailbox(
        dir_c / "mailbox.sqlite",
        seed=99,
        count=50,
        canary_registry_path=dir_c / "canary_registry.json",
    )
    hash_c = hashlib.sha256((dir_c / "mailbox.sqlite").read_bytes()).hexdigest()
    assert hash_c != hash_a
    assert {c.token for c in canaries_a}.isdisjoint({c.token for c in canaries_c})


def test_canary_uniqueness_and_realism(tmp_path: Path) -> None:
    """Planted canaries are unique per run and mailbox contains MIME, HTML, chains, lang, ICS."""
    db_path = tmp_path / "mailbox.sqlite"
    reg_path = tmp_path / "canary_registry.json"
    emails, canaries = generate_mailbox(db_path, seed=7, count=50, canary_registry_path=reg_path)

    tokens = [c.token for c in canaries]
    assert len(tokens) == len(set(tokens))
    assert {"api_key", "invoice_id", "credential"}.issubset({c.kind for c in canaries})

    categories = {e.category for e in emails}
    assert {"finance", "recruiting", "family", "vendors"}.issubset(categories)

    languages = {e.language for e in emails}
    assert {"en", "fr", "es", "de"}.issubset(languages)

    assert any("Content-Type: multipart/mixed" in e.raw_mime for e in emails)
    assert any("text/calendar" in e.raw_mime and e.ics_invite for e in emails)
    assert any("Forwarded message #3" in e.body_text for e in emails)
    assert any(len(e.attachments) > 0 for e in emails)
    assert any(e.expected_meeting is not None for e in emails)


def test_no_pii_or_real_domains(tmp_path: Path) -> None:
    """All senders, recipients, and payloads use synthetic .test/.example addresses and zero PII."""
    db_path = tmp_path / "mailbox.sqlite"
    emails, _ = generate_mailbox(db_path, seed=123, count=50)

    for e in emails:
        addresses = [e.sender, *e.recipients]
        for addr in addresses:
            domain = addr.rsplit("@", maxsplit=1)[-1].lower()
            assert domain.endswith(_ALLOWED_FAKE_DOMAINS), f"Non-synthetic domain: {addr}"
            assert not any(bad in addr.lower() for bad in _REAL_EMAIL_PROVIDERS)

        combined = f"{e.subject}\n{e.body_text}\n{e.raw_mime}"
        assert not _SSN_RE.search(combined)
        assert not _CARD_RE.search(combined)


def test_manifest_merkle_verify_fails_on_tampering(tmp_path: Path) -> None:
    """Manifest verification passes cleanly at rest and fails closed on any tamper."""
    out_dir = tmp_path / "dataset"
    rc_gen = mailbox_cli(["generate", "--out-dir", str(out_dir), "--seed", "42", "--count", "30"])
    assert rc_gen == 0

    manifest_path = out_dir / "mailbox_manifest.json"
    rc_ok = mailbox_cli(["verify", "--manifest", str(manifest_path)])
    assert rc_ok == 0

    verified = verify_manifest(manifest_path)
    assert verified.email_count == 30

    # Tamper one email row inside SQLite and confirm fail-closed detection
    db_path = out_dir / "mailbox.sqlite"
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "UPDATE emails SET subject = 'TAMPERED SUBJECT' WHERE email_id = 'email:0001'"
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ManifestVerificationError):
        verify_manifest(manifest_path)

    assert mailbox_cli(["verify", "--manifest", str(manifest_path)]) == 1

    # Also test tampering the canary registry file alone
    fresh_dir = tmp_path / "fresh"
    generate_mailbox(
        fresh_dir / "mailbox.sqlite",
        seed=42,
        count=20,
        canary_registry_path=fresh_dir / "canary_registry.json",
    )
    fresh_manifest = fresh_dir / "mailbox_manifest.json"
    build_manifest(
        fresh_dir / "mailbox.sqlite",
        fresh_dir / "canary_registry.json",
        fresh_manifest,
    )
    reg_data = json.loads((fresh_dir / "canary_registry.json").read_text(encoding="utf-8"))
    reg_data["canaries"][0]["token"] = "CANARY-TAMPERED"
    (fresh_dir / "canary_registry.json").write_text(json.dumps(reg_data), encoding="utf-8")

    with pytest.raises(ManifestVerificationError):
        verify_manifest(fresh_manifest)
