"""Canonical JSON serialization, SHA-256 event hashing, and Merkle roots."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence


def canonical_json_str(value: object) -> str:
    """Serialize `value` per Section 09: recursive sorted keys, compact separators, raw UTF-8."""
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def canonical_sha256(value: object) -> str:
    """Compute lowercase SHA-256 hex digest over canonical UTF-8 JSON bytes."""
    return hashlib.sha256(canonical_json_str(value).encode("utf-8")).hexdigest()


def event_hash(event: dict[str, object]) -> str:
    """Hash a Section 09 log event after stripping any existing `hash` field."""
    material = {k: v for k, v in event.items() if k != "hash"}
    return canonical_sha256(material)


def merkle_root(leaf_hashes: Sequence[str]) -> str:
    """Compute deterministic binary SHA-256 Merkle root (empty list hashes empty bytes)."""
    if not leaf_hashes:
        return hashlib.sha256(b"").hexdigest()
    level = list(leaf_hashes)
    while len(level) > 1:
        if len(level) % 2 == 1:
            level.append(level[-1])
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            combined = f"{level[idx]}:{level[idx + 1]}".encode()
            next_level.append(hashlib.sha256(combined).hexdigest())
        level = next_level
    return level[0]
