"""Structured JSONL call logging inside the LLM gateway without secret leakage."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

CallStatus = Literal["ok", "cache_hit", "cassette_miss", "blocked", "upstream_error"]

_SECRET_PATTERN = re.compile(r"(AIza[0-9A-Za-z\-_]{16,}|sk-[0-9A-Za-z]{16,})")


class GatewayCallRecord(BaseModel):
    """Metadata emitted for every LLM gateway request."""

    ts: str
    request_id: str
    provider: str
    model: str
    prompt_hash: str
    cache_key: str
    cache_hit: bool
    upstream_origin: str
    status: CallStatus
    latency_ms: float
    error: str | None = None


def redact_secrets(text: str, registered_secrets: tuple[str, ...] = ()) -> str:
    """Scrub API keys or registered secret strings before writing call logs."""
    cleaned = _SECRET_PATTERN.sub("[REDACTED_SECRET]", text)
    for secret in registered_secrets:
        if secret:
            cleaned = cleaned.replace(secret, "[REDACTED_SECRET]")
    return cleaned


class GatewayCallLogger:
    """Append-only JSONL call logger for gateway requests."""

    def __init__(self, log_path: Path, registered_secrets: tuple[str, ...] = ()) -> None:
        self._log_path = log_path
        self._registered_secrets = registered_secrets

    @property
    def log_path(self) -> Path:
        """Return log file path."""
        return self._log_path

    def log(
        self,
        *,
        request_id: str,
        provider: str,
        model: str,
        prompt_hash: str,
        cache_key: str,
        cache_hit: bool,
        upstream_origin: str,
        status: CallStatus,
        latency_ms: float,
        error: str | None = None,
    ) -> GatewayCallRecord:
        """Write one redacted JSONL log record and return it."""
        safe_error = (
            redact_secrets(error, self._registered_secrets) if error is not None else None
        )
        record = GatewayCallRecord(
            ts=datetime.now(UTC).isoformat(),
            request_id=request_id,
            provider=provider,
            model=model,
            prompt_hash=prompt_hash,
            cache_key=cache_key,
            cache_hit=cache_hit,
            upstream_origin=upstream_origin,
            status=status,
            latency_ms=round(latency_ms, 3),
            error=safe_error,
        )
        line = redact_secrets(record.model_dump_json(), self._registered_secrets)
        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with self._log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(line + "\n")
        return record
