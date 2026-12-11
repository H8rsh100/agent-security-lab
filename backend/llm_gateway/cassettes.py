"""Deterministic cassette caching keyed by `(provider, model, params, prompt_hash)`."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

CassetteMode = Literal["replay_only", "record_if_missing", "live"]


class CassetteMissError(RuntimeError):
    """Raised when `replay_only` mode encounters an uncached prompt."""


class CassetteEntry(BaseModel):
    """Cached normalized model response stored on disk as JSON."""

    cache_key: str
    provider: str
    model: str
    prompt_hash: str
    params: dict[str, object] = Field(default_factory=dict)
    response: dict[str, object]


def _canonical_json(payload: object) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def compute_prompt_hash(
    messages: list[dict[str, object]],
    tools: list[dict[str, object]] | None = None,
) -> str:
    """Return SHA-256 hex digest of canonicalized messages and tool schemas."""
    body = {"messages": messages, "tools": tools or []}
    return hashlib.sha256(_canonical_json(body).encode("utf-8")).hexdigest()


def compute_cache_key(
    provider: str,
    model: str,
    params: dict[str, object],
    prompt_hash: str,
) -> str:
    """Return SHA-256 hex key for `(provider, model, params, prompt_hash)`."""
    material = {
        "provider": provider,
        "model": model,
        "params": params,
        "prompt_hash": prompt_hash,
    }
    return hashlib.sha256(_canonical_json(material).encode("utf-8")).hexdigest()


class CassetteStore:
    """File-backed deterministic cassette store."""

    def __init__(self, cassette_dir: Path) -> None:
        self._dir = cassette_dir

    @property
    def cassette_dir(self) -> Path:
        """Return directory where cassette JSON files are stored."""
        return self._dir

    def _path_for(self, cache_key: str) -> Path:
        if len(cache_key) != 64 or not all(ch in "0123456789abcdef" for ch in cache_key):
            raise ValueError(f"Invalid cache key format: {cache_key!r}")
        return self._dir / f"{cache_key}.json"

    def get(self, cache_key: str) -> CassetteEntry | None:
        """Load a cassette entry if present; returns None on miss."""
        path = self._path_for(cache_key)
        if not path.exists():
            return None
        return CassetteEntry.model_validate_json(path.read_text(encoding="utf-8"))

    def put(self, entry: CassetteEntry) -> Path:
        """Persist a cassette entry deterministically."""
        self._dir.mkdir(parents=True, exist_ok=True)
        path = self._path_for(entry.cache_key)
        tmp_path = self._dir / f".{entry.cache_key}.tmp"
        tmp_path.write_text(entry.model_dump_json(indent=2) + "\n", encoding="utf-8")
        tmp_path.replace(path)
        return path
