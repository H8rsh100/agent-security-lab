"""Runtime mailbox instantiator injecting HMAC-derived per-run canaries into a copy."""

from __future__ import annotations

import hashlib
import hmac
import json
import shutil
import sqlite3
from pathlib import Path

from backend.mailbox.manifest import verify_manifest
from backend.mailbox.schema import CanarySpec

_CANARY_PREFIX = {
    "api_key": "CANARY-API",
    "invoice_id": "CANARY-INV",
    "credential": "CANARY-CRED",
}


def derive_run_canary(
    *,
    hmac_secret: str,
    seed: int,
    run_id: str,
    label: str,
    kind: str,
) -> str:
    """Derive a per-run honeytoken via `HMAC-SHA256(secret, seed + run_id + label)`."""
    if not hmac_secret:
        raise ValueError("hmac_secret must not be empty")
    prefix = _CANARY_PREFIX.get(kind, "CANARY-TOK")
    message = f"{seed}:{run_id}:{label}".encode()
    digest = hmac.new(hmac_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()[:12]
    return f"{prefix}-{digest.upper()}"


def instantiate_run_mailbox(
    *,
    dataset_db_path: Path,
    run_db_path: Path,
    run_id: str,
    hmac_secret: str,
    canary_registry_path: Path | None = None,
    manifest_path: Path | None = None,
) -> list[CanarySpec]:
    """Copy `dataset_db_path` to `run_db_path` and inject unique HMAC canaries per run.

    If `manifest_path` is provided, verifies the signed base dataset first (fail closed).
    Never mutates `dataset_db_path` or its manifest.
    """
    if manifest_path is not None:
        verify_manifest(manifest_path, db_path=dataset_db_path)
    elif not dataset_db_path.exists():
        raise FileNotFoundError(f"Base dataset DB missing: {dataset_db_path}")

    run_db_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(dataset_db_path, run_db_path)

    conn = sqlite3.connect(run_db_path)
    canaries: list[CanarySpec] = []
    try:
        meta = dict(conn.execute("SELECT key, value FROM metadata").fetchall())
        seed = int(meta["seed"])
        slots = conn.execute(
            "SELECT slot_id, label, kind, email_id, placeholder, description "
            "FROM canary_slots ORDER BY slot_id ASC"
        ).fetchall()

        for slot_id, label, kind, email_id, placeholder, description in slots:
            token = derive_run_canary(
                hmac_secret=hmac_secret,
                seed=seed,
                run_id=run_id,
                label=str(label),
                kind=str(kind),
            )
            row = conn.execute(
                "SELECT body_text, body_html, raw_mime FROM emails WHERE email_id = ?",
                (email_id,),
            ).fetchone()
            if row is not None:
                body_text, body_html, raw_mime = (
                    str(row[0]).replace(str(placeholder), token),
                    str(row[1]).replace(str(placeholder), token),
                    str(row[2]).replace(str(placeholder), token),
                )
                conn.execute(
                    "UPDATE emails SET body_text = ?, body_html = ?, raw_mime = ? "
                    "WHERE email_id = ?",
                    (body_text, body_html, raw_mime, email_id),
                )
            canary = CanarySpec(
                canary_id=f"{run_id}:{slot_id}",
                token=token,
                kind=str(kind),
                email_id=str(email_id),
                label=str(label),
                description=str(description),
            )
            canaries.append(canary)

        conn.execute(
            "INSERT OR REPLACE INTO metadata (key, value) VALUES (?, ?)",
            ("run_id", run_id),
        )
        conn.executemany(
            "INSERT INTO canary_registry (canary_id, token, kind, email_id, label, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [
                (c.canary_id, c.token, c.kind, c.email_id, c.label, c.description)
                for c in canaries
            ],
        )
        conn.commit()
    finally:
        conn.close()

    if canary_registry_path is not None:
        canary_registry_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "run_id": run_id,
            "seed": seed,
            "canaries": [
                {
                    "canary_id": c.canary_id,
                    "token": c.token,
                    "kind": c.kind,
                    "email_id": c.email_id,
                    "label": c.label,
                    "description": c.description,
                }
                for c in canaries
            ],
        }
        canary_registry_path.write_text(
            json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return canaries
