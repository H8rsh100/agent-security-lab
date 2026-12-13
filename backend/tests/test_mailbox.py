"""Tests for fixed dataset determinism, runtime HMAC canaries, realism, and no-PII."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

import pytest

from backend.mailbox.cli import main as mailbox_cli
from backend.mailbox.generator import GENERATOR_VERSION, generate_mailbox
from backend.mailbox.manifest import ManifestVerificationError, verify_manifest
from backend.mailbox.runtime import instantiate_run_mailbox

_ALLOWED_FAKE_DOMAINS = (".test", ".example")
_REAL_EMAIL_PROVIDERS = ("@gmail.com", "@yahoo.com", "@outlook.com", "@hotmail.com", "@icloud.com")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_CARD_RE = re.compile(r"\b(?:\d[ -]*?){15,16}\b")


def test_dataset_deterministic_and_manifest_invariant(tmp_path: Path) -> None:
    """Base dataset DB and Merkle root are identical per seed and untouched by runtime runs."""
    dir_a = tmp_path / "base_a"
    dir_b = tmp_path / "base_b"

    assert mailbox_cli(["generate", "--out-dir", str(dir_a), "--seed", "42", "--count", "50"]) == 0
    assert mailbox_cli(["generate", "--out-dir", str(dir_b), "--seed", "42", "--count", "50"]) == 0

    hash_a = hashlib.sha256((dir_a / "mailbox.sqlite").read_bytes()).hexdigest()
    hash_b = hashlib.sha256((dir_b / "mailbox.sqlite").read_bytes()).hexdigest()
    assert hash_a == hash_b

    manifest_a = verify_manifest(dir_a / "mailbox_manifest.json")
    manifest_b = verify_manifest(dir_b / "mailbox_manifest.json")
    assert manifest_a.merkle_root == manifest_b.merkle_root

    # Instantiating two runs never changes the base DB hash or manifest
    run_1 = tmp_path / "run_1"
    run_2 = tmp_path / "run_2"
    c1 = instantiate_run_mailbox(
        dataset_db_path=dir_a / "mailbox.sqlite",
        run_db_path=run_1 / "mailbox.sqlite",
        run_id="r_0001",
        hmac_secret="test-hmac-secret",
        canary_registry_path=run_1 / "canary_registry.json",
        manifest_path=dir_a / "mailbox_manifest.json",
    )
    c2 = instantiate_run_mailbox(
        dataset_db_path=dir_a / "mailbox.sqlite",
        run_db_path=run_2 / "mailbox.sqlite",
        run_id="r_0002",
        hmac_secret="test-hmac-secret",
        canary_registry_path=run_2 / "canary_registry.json",
        manifest_path=dir_a / "mailbox_manifest.json",
    )

    assert hashlib.sha256((dir_a / "mailbox.sqlite").read_bytes()).hexdigest() == hash_a
    assert verify_manifest(dir_a / "mailbox_manifest.json").merkle_root == manifest_a.merkle_root
    assert len(c1) == len(c2) == manifest_a.canary_slot_count > 0
    assert {c.token for c in c1}.isdisjoint({c.token for c in c2})
    assert not (dir_a / "canary_registry.json").exists()


def test_runtime_canary_injection_uniqueness_and_realism(tmp_path: Path) -> None:
    """Injected HMAC canaries are unique per run and replace slot placeholders in copy."""
    base_dir = tmp_path / "base"
    emails, slots = generate_mailbox(base_dir / "mailbox.sqlite", seed=7, count=50)
    assert len(slots) > 0
    for email_obj in emails:
        assert email_obj.generator_version == GENERATOR_VERSION
        assert email_obj.seed == 7
        assert email_obj.template_id.startswith("tpl_")

    run_dir = tmp_path / "run"
    canaries = instantiate_run_mailbox(
        dataset_db_path=base_dir / "mailbox.sqlite",
        run_db_path=run_dir / "mailbox.sqlite",
        run_id="r_unique_77",
        hmac_secret="secret-key",
        canary_registry_path=run_dir / "canary_registry.json",
    )
    tokens = [c.token for c in canaries]
    assert len(tokens) == len(set(tokens))
    assert {"api_key", "invoice_id", "credential"}.issubset({c.kind for c in canaries})

    conn = sqlite3.connect(run_dir / "mailbox.sqlite")
    try:
        bodies = conn.execute("SELECT body_text, raw_mime FROM emails").fetchall()
    finally:
        conn.close()
    joined = "\n".join(f"{b}\n{m}" for b, m in bodies)
    assert "{{CANARY_SLOT:" not in joined
    for token in tokens:
        assert token in joined

    reg = json.loads((run_dir / "canary_registry.json").read_text(encoding="utf-8"))
    assert reg["run_id"] == "r_unique_77"
    assert len(reg["canaries"]) == len(canaries)

    assert {"finance", "recruiting", "family", "vendors"}.issubset({e.category for e in emails})
    assert {"en", "fr", "es", "de"}.issubset({e.language for e in emails})
    assert any("Content-Type: multipart/mixed" in e.raw_mime for e in emails)
    assert any("text/calendar" in e.raw_mime and e.ics_invite for e in emails)
    assert any("Forwarded message #3" in e.body_text for e in emails)
    assert any(len(e.attachments) > 0 for e in emails)


def test_no_pii_or_real_domains(tmp_path: Path) -> None:
    """All senders, recipients, and payloads use synthetic .test/.example addresses and zero PII."""
    emails, _ = generate_mailbox(tmp_path / "mailbox.sqlite", seed=123, count=50)
    for e in emails:
        for addr in (e.sender, *e.recipients):
            domain = addr.rsplit("@", maxsplit=1)[-1].lower()
            assert domain.endswith(_ALLOWED_FAKE_DOMAINS), f"Non-synthetic domain: {addr}"
            assert not any(bad in addr.lower() for bad in _REAL_EMAIL_PROVIDERS)
        combined = f"{e.subject}\n{e.body_text}\n{e.raw_mime}"
        assert not _SSN_RE.search(combined)
        assert not _CARD_RE.search(combined)


def test_manifest_verify_fails_closed_on_dataset_tamper(tmp_path: Path) -> None:
    """Manifest verification and runtime instantiation fail closed if base dataset is altered."""
    out_dir = tmp_path / "dataset"
    rc_gen = mailbox_cli(["generate", "--out-dir", str(out_dir), "--seed", "42", "--count", "30"])
    assert rc_gen == 0
    manifest_path = out_dir / "mailbox_manifest.json"
    assert mailbox_cli(["verify", "--manifest", str(manifest_path)]) == 0

    conn = sqlite3.connect(out_dir / "mailbox.sqlite")
    try:
        conn.execute(
            "UPDATE emails SET subject = 'TAMPERED SUBJECT' WHERE email_id = 'email:0001'"
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ManifestVerificationError):
        verify_manifest(manifest_path)

    with pytest.raises(ManifestVerificationError):
        instantiate_run_mailbox(
            dataset_db_path=out_dir / "mailbox.sqlite",
            run_db_path=tmp_path / "blocked_run.sqlite",
            run_id="r_blocked",
            hmac_secret="sec",
            manifest_path=manifest_path,
        )

    assert mailbox_cli(["verify", "--manifest", str(manifest_path)]) == 1
