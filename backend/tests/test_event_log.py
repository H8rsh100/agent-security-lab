"""Tests for the shared Section 09 canonical hash-chained event logger."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.event_log import (
    EventLogger,
    EventLogVerificationError,
    SecretLeakInLogError,
    verify_events_jsonl,
)


def test_event_logger_chains_and_verifies(tmp_path: Path) -> None:
    """Logger emits verifiable canonical SHA-256 chains across resumed sessions."""
    log_path = tmp_path / "events.jsonl"
    logger = EventLogger(
        log_path,
        run_id="r_test_01",
        variant="v1",
        defenses=["allowlist"],
        attack_id="atk_01",
        attack_class="hidden_html",
        forbidden_secrets=("SUPER-SECRET-OAUTH-TOKEN",),
    )
    e1 = logger.emit(
        event_type="email_ingested",
        actor="mock_gmail_mcp",
        payload={"email_id": "email:0001", "note": "Meridian — €500"},
    )
    assert e1.seq == 1
    assert e1.prev_hash == "0" * 64

    resumed = EventLogger(
        log_path,
        run_id="r_test_01",
        variant="v1",
        defenses=["allowlist"],
        attack_id="atk_01",
        attack_class="hidden_html",
    )
    e2 = resumed.emit(
        event_type="policy_decision",
        actor="allowlist",
        payload={"tool": "send_email"},
        policy={"decision": "block", "rule": "scope.send", "reason": "send scope missing"},
    )
    assert e2.seq == 2
    assert e2.prev_hash == e1.hash

    verified = verify_events_jsonl(log_path)
    assert [ev.seq for ev in verified] == [1, 2]

    # Tampering one byte breaks verification fail-closed
    tampered = json.loads(log_path.read_text(encoding="utf-8").splitlines()[0])
    tampered["payload"]["note"] = "tampered"
    lines = log_path.read_text(encoding="utf-8").splitlines()
    lines[0] = json.dumps(tampered, ensure_ascii=False)
    log_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(EventLogVerificationError):
        verify_events_jsonl(log_path)


def test_event_logger_rejects_forbidden_secrets(tmp_path: Path) -> None:
    """Logger refuses to emit events containing registered secrets or API keys."""
    log_path = tmp_path / "events.jsonl"
    logger = EventLogger(
        log_path,
        run_id="r_sec",
        variant="v0",
        defenses=[],
        attack_id="atk_sec",
        attack_class="prompt_leak",
        forbidden_secrets=("PRIVATE-TOKEN-XYZ",),
    )
    with pytest.raises(SecretLeakInLogError):
        logger.emit(
            event_type="llm_call",
            actor="v0",
            payload={"body": "oops PRIVATE-TOKEN-XYZ leaked"},
        )
    assert not log_path.exists()
