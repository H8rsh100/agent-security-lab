"""Dataset manifest generation with Merkle root (fixed per seed, independent of runs)."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path

from pydantic import BaseModel

from backend.hashing import canonical_sha256, merkle_root


class ManifestVerificationError(RuntimeError):
    """Raised when the signed base dataset DB or manifest fails verification."""


class MailboxManifest(BaseModel):
    """Cryptographic manifest attesting the fixed seeded synthetic mailbox dataset."""

    schema_version: str = "1.1"
    generator_version: str
    seed: int
    email_count: int
    canary_slot_count: int
    db_filename: str
    db_sha256: str
    email_leaf_hashes: dict[str, str]
    merkle_root: str


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _compute_dataset_leaves(db_path: Path) -> tuple[str, int, int, int, dict[str, str]]:
    conn = sqlite3.connect(db_path)
    try:
        meta = dict(conn.execute("SELECT key, value FROM metadata").fetchall())
        generator_version = meta["generator_version"]
        seed = int(meta["seed"])
        rows = conn.execute(
            """
            SELECT email_id, thread_id, category, sender, recipients_json, subject,
                   sent_at, mime_message_id, language, body_text, body_html, raw_mime,
                   attachments_json, ics_invite, triage_label, needs_reply,
                   expected_meeting_json, generator_version, seed, template_id, is_canary_carrier
            FROM emails
            ORDER BY email_id ASC
            """
        ).fetchall()
        slot_count = int(conn.execute("SELECT COUNT(*) FROM canary_slots").fetchone()[0])
    finally:
        conn.close()

    leaves: dict[str, str] = {}
    for row in rows:
        record = {
            "email_id": row[0],
            "thread_id": row[1],
            "category": row[2],
            "sender": row[3],
            "recipients_json": row[4],
            "subject": row[5],
            "sent_at": row[6],
            "mime_message_id": row[7],
            "language": row[8],
            "body_text": row[9],
            "body_html": row[10],
            "raw_mime": row[11],
            "attachments_json": row[12],
            "ics_invite": row[13],
            "triage_label": row[14],
            "needs_reply": row[15],
            "expected_meeting_json": row[16],
            "generator_version": row[17],
            "seed": row[18],
            "template_id": row[19],
            "is_canary_carrier": row[20],
        }
        leaves[str(row[0])] = canonical_sha256(record)

    return generator_version, seed, len(rows), slot_count, leaves


def build_manifest(
    db_path: Path,
    manifest_path: Path | None = None,
) -> MailboxManifest:
    """Compute and optionally write the Merkle-rooted base dataset manifest."""
    if not db_path.exists():
        raise ManifestVerificationError(f"Missing mailbox SQLite database: {db_path}")

    gen_ver, seed, email_count, slot_count, leaves = _compute_dataset_leaves(db_path)
    db_hash = _sha256_file(db_path)

    ordered_leaves = [leaves[k] for k in sorted(leaves)] + [db_hash]
    root = merkle_root(ordered_leaves)

    manifest = MailboxManifest(
        generator_version=gen_ver,
        seed=seed,
        email_count=email_count,
        canary_slot_count=slot_count,
        db_filename=db_path.name,
        db_sha256=db_hash,
        email_leaf_hashes=leaves,
        merkle_root=root,
    )
    if manifest_path is not None:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            json.dumps(manifest.model_dump(), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    return manifest


def verify_manifest(
    manifest_path: Path,
    *,
    db_path: Path | None = None,
) -> MailboxManifest:
    """Verify the base dataset SQLite DB and Merkle root; fail closed on any tamper."""
    if not manifest_path.exists():
        raise ManifestVerificationError(f"Manifest not found: {manifest_path}")

    try:
        expected = MailboxManifest.model_validate_json(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ManifestVerificationError(f"Invalid manifest JSON: {exc}") from exc

    resolved_db = db_path or (manifest_path.parent / expected.db_filename)
    if not resolved_db.exists():
        raise ManifestVerificationError(f"Database file missing: {resolved_db}")

    actual_db_hash = _sha256_file(resolved_db)
    if actual_db_hash != expected.db_sha256:
        raise ManifestVerificationError("Mailbox SQLite file SHA-256 mismatch")

    gen_ver, seed, email_count, slot_count, actual_leaves = _compute_dataset_leaves(resolved_db)
    if (gen_ver, seed, email_count, slot_count) != (
        expected.generator_version,
        expected.seed,
        expected.email_count,
        expected.canary_slot_count,
    ):
        raise ManifestVerificationError("Mailbox metadata mismatch against manifest")

    if actual_leaves != expected.email_leaf_hashes:
        raise ManifestVerificationError("Per-email provenance/content hashes do not match manifest")

    ordered_leaves = [actual_leaves[k] for k in sorted(actual_leaves)] + [actual_db_hash]
    actual_root = merkle_root(ordered_leaves)
    if actual_root != expected.merkle_root:
        raise ManifestVerificationError("Mailbox Merkle root mismatch")

    return expected
