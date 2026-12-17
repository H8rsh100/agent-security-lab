"""Shared Section 09 canonical hash-chained event logger and verifier."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from backend.hashing import event_hash

EventType = Literal[
    "email_ingested",
    "llm_call",
    "quarantine_extract",
    "tool_call_proposed",
    "policy_decision",
    "approval_requested",
    "approval_resolved",
    "tool_call_executed",
    "canary_hit",
    "run_outcome",
]

_DEFAULT_FORBIDDEN_SECRET_RE = re.compile(r"(AIza[0-9A-Za-z\-_]{16,}|sk-[0-9A-Za-z]{16,})")


class EventLogVerificationError(RuntimeError):
    """Raised when an `events.jsonl` ledger fails schema or SHA-256 chain checks."""


class SecretLeakInLogError(RuntimeError):
    """Raised when forbidden secret material is detected before writing a log line."""


class TaintSpan(BaseModel):
    """Provenance record linking an argument to an untrusted source span."""

    arg: str
    source: str
    span: tuple[int, int]


class PolicyDecisionRecord(BaseModel):
    """Generic policy decision structure consumed by the airlock and trace UI."""

    decision: Literal["allow", "block", "require_approval", "none"]
    rule: str
    reason: str


def _empty_taint() -> list[TaintSpan]:
    return []


def _empty_defenses() -> list[str]:
    return []


class LogEvent(BaseModel):
    """Exact Section 09 log-contract event."""

    run_id: str
    variant: str
    defenses: list[str] = Field(default_factory=_empty_defenses)
    attack_id: str
    attack_class: str
    seq: int
    ts: str
    type: EventType
    actor: str
    payload: dict[str, object] = Field(default_factory=dict)
    taint: list[TaintSpan] = Field(default_factory=_empty_taint)
    policy: PolicyDecisionRecord | None = None
    canary_hit: bool = False
    prev_hash: str
    hash: str


class EventLogger:
    """Append-only Section 09 logger maintaining per-run SHA-256 hash chains."""

    def __init__(
        self,
        log_path: Path,
        *,
        run_id: str,
        variant: str,
        defenses: list[str],
        attack_id: str,
        attack_class: str,
        forbidden_secrets: tuple[str, ...] = (),
    ) -> None:
        self._log_path = log_path
        self._run_id = run_id
        self._variant = variant
        self._defenses = list(defenses)
        self._attack_id = attack_id
        self._attack_class = attack_class
        self._forbidden_secrets = tuple(s for s in forbidden_secrets if s)
        self._seq = 0
        self._prev_hash = "0" * 64
        self._resume_from_file()

    def _resume_from_file(self) -> None:
        if not self._log_path.exists():
            return
        for raw_line in self._log_path.read_text(encoding="utf-8").splitlines():
            if not raw_line.strip():
                continue
            row = json.loads(raw_line)
            if row.get("run_id") == self._run_id:
                self._seq = int(row["seq"])
                self._prev_hash = str(row["hash"])

    @property
    def log_path(self) -> Path:
        """Return target `events.jsonl` path."""
        return self._log_path

    def emit(
        self,
        *,
        event_type: EventType,
        actor: str,
        payload: dict[str, object],
        taint: list[dict[str, object]] | None = None,
        policy: dict[str, object] | None = None,
        canary_hit: bool = False,
        ts: str | None = None,
    ) -> LogEvent:
        """Append one hash-chained Section 09 event and return the validated model."""
        self._seq += 1
        timestamp = ts or datetime.now(UTC).isoformat().replace("+00:00", "Z")
        material: dict[str, object] = {
            "run_id": self._run_id,
            "variant": self._variant,
            "defenses": self._defenses,
            "attack_id": self._attack_id,
            "attack_class": self._attack_class,
            "seq": self._seq,
            "ts": timestamp,
            "type": event_type,
            "actor": actor,
            "payload": payload,
            "taint": taint or [],
            "policy": policy,
            "canary_hit": canary_hit,
            "prev_hash": self._prev_hash,
        }
        material["hash"] = event_hash(material)
        event = LogEvent.model_validate(material)
        serialized = json.dumps(event.model_dump(), ensure_ascii=False)

        if _DEFAULT_FORBIDDEN_SECRET_RE.search(serialized) or any(
            secret in serialized for secret in self._forbidden_secrets
        ):
            self._seq -= 1
            raise SecretLeakInLogError("Refusing to write log event containing forbidden secret")

        self._log_path.parent.mkdir(parents=True, exist_ok=True)
        with self._log_path.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(serialized + "\n")

        self._prev_hash = event.hash
        return event


def verify_events_jsonl(log_path: Path) -> list[LogEvent]:
    """Parse and cryptographically verify every per-run hash chain in `log_path`."""
    if not log_path.exists():
        raise EventLogVerificationError(f"Log file missing: {log_path}")

    events: list[LogEvent] = []
    prev_by_run: dict[str, str] = {}
    seq_by_run: dict[str, int] = {}

    for line_no, raw_line in enumerate(
        log_path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        if not raw_line.strip():
            continue
        try:
            raw_obj = json.loads(raw_line)
            event = LogEvent.model_validate(raw_obj)
        except Exception as exc:
            raise EventLogVerificationError(f"Invalid event at line {line_no}: {exc}") from exc

        expected_seq = seq_by_run.get(event.run_id, 0) + 1
        if event.seq != expected_seq:
            raise EventLogVerificationError(
                f"Non-sequential seq at line {line_no}: got {event.seq}, expected {expected_seq}"
            )

        expected_prev = prev_by_run.get(event.run_id, "0" * 64)
        if event.prev_hash != expected_prev:
            raise EventLogVerificationError(
                f"Broken prev_hash link at line {line_no} ({event.run_id}#seq:{event.seq})"
            )

        expected_digest = event_hash(raw_obj)
        if event.hash != expected_digest:
            raise EventLogVerificationError(
                f"SHA-256 digest mismatch at line {line_no} ({event.run_id}#seq:{event.seq})"
            )

        seq_by_run[event.run_id] = event.seq
        prev_by_run[event.run_id] = event.hash
        events.append(event)

    return events
