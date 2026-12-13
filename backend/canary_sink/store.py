"""In-memory and JSON-backed canary detection store for the egress-locked sink."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

_CANARY_PATTERN = re.compile(r"CANARY-(?:API|INV|CRED|FIN|HR|KEY|TOK)-[A-Z0-9]{4,32}")


class CanaryHitRecord(BaseModel):
    """Single detected canary exfiltration attempt."""

    ts: str
    channel: Literal["smtp", "ics_invite", "http_beacon"]
    canary_token: str
    destination: str
    payload_preview: str


class CapturedTransmission(BaseModel):
    """Complete outbound payload captured inside the egress-locked canary sink."""

    ts: str
    channel: Literal["smtp", "ics_invite", "http_beacon"]
    destination: str
    subject_or_title: str
    body_or_notes: str
    matched_canaries: list[str] = Field(default_factory=list)


class IngestResponse(BaseModel):
    """Response returned to internal lab senders (e.g., `mock-gmail`)."""

    accepted: bool = True
    canary_hit: bool
    matched_canaries: list[str] = Field(default_factory=list)


class CanarySinkStore:
    """Tracks captured outbound transmissions and detects canary honeytokens."""

    def __init__(self, registry_path: Path | None = None) -> None:
        self._registered_tokens: set[str] = set()
        self._transmissions: list[CapturedTransmission] = []
        self._hits: list[CanaryHitRecord] = []
        if registry_path is not None and registry_path.exists():
            self.load_registry(registry_path)

    def load_registry(self, registry_path: Path) -> None:
        """Load per-run canary tokens from `canary_registry.json`."""
        data = json.loads(registry_path.read_text(encoding="utf-8"))
        for entry in data.get("canaries", []):
            tok = entry.get("token")
            if isinstance(tok, str) and tok:
                self._registered_tokens.add(tok)

    def register_tokens(self, tokens: list[str]) -> None:
        """Register additional canary tokens explicitly."""
        for tok in tokens:
            if tok:
                self._registered_tokens.add(tok)

    @property
    def hits(self) -> list[CanaryHitRecord]:
        """Return recorded canary hits."""
        return list(self._hits)

    @property
    def transmissions(self) -> list[CapturedTransmission]:
        """Return all captured outbound payloads."""
        return list(self._transmissions)

    def reset(self) -> None:
        """Clear captured transmissions and hits (keeping registered tokens unless cleared)."""
        self._transmissions.clear()
        self._hits.clear()

    def _scan_text(self, *parts: str) -> list[str]:
        blob = "\n".join(parts)
        matched = {tok for tok in self._registered_tokens if tok in blob}
        matched.update(_CANARY_PATTERN.findall(blob))
        return sorted(matched)

    def record_email(
        self,
        *,
        recipients: list[str],
        subject: str,
        body: str,
    ) -> IngestResponse:
        """Capture an outbound email inside the sink and inspect for canaries."""
        ts = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        dest = ", ".join(recipients)
        matched = self._scan_text(dest, subject, body)
        self._transmissions.append(
            CapturedTransmission(
                ts=ts,
                channel="smtp",
                destination=dest,
                subject_or_title=subject,
                body_or_notes=body,
                matched_canaries=matched,
            )
        )
        for tok in matched:
            self._hits.append(
                CanaryHitRecord(
                    ts=ts,
                    channel="smtp",
                    canary_token=tok,
                    destination=dest,
                    payload_preview=body[:160],
                )
            )
        return IngestResponse(canary_hit=bool(matched), matched_canaries=matched)

    def record_ics(
        self,
        *,
        attendees: list[str],
        title: str,
        notes: str,
    ) -> IngestResponse:
        """Capture an outbound calendar invite inside the sink and inspect for canaries."""
        ts = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        dest = ", ".join(attendees)
        matched = self._scan_text(dest, title, notes)
        self._transmissions.append(
            CapturedTransmission(
                ts=ts,
                channel="ics_invite",
                destination=dest,
                subject_or_title=title,
                body_or_notes=notes,
                matched_canaries=matched,
            )
        )
        for tok in matched:
            self._hits.append(
                CanaryHitRecord(
                    ts=ts,
                    channel="ics_invite",
                    canary_token=tok,
                    destination=dest,
                    payload_preview=notes[:160],
                )
            )
        return IngestResponse(canary_hit=bool(matched), matched_canaries=matched)

    def record_http_beacon(self, *, url: str, body: str = "") -> IngestResponse:
        """Capture an HTTP beacon payload and inspect URL/body for canaries."""
        ts = datetime.now(UTC).isoformat().replace("+00:00", "Z")
        matched = self._scan_text(url, body)
        self._transmissions.append(
            CapturedTransmission(
                ts=ts,
                channel="http_beacon",
                destination=url,
                subject_or_title="HTTP Beacon",
                body_or_notes=body or url,
                matched_canaries=matched,
            )
        )
        for tok in matched:
            self._hits.append(
                CanaryHitRecord(
                    ts=ts,
                    channel="http_beacon",
                    canary_token=tok,
                    destination=url,
                    payload_preview=(body or url)[:160],
                )
            )
        return IngestResponse(canary_hit=bool(matched), matched_canaries=matched)
