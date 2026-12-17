"""Tests for Prompt A Task 3: Mock Gmail MCP server, scopes, sink delivery, and manifest."""

from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import cast

import httpx
import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from starlette.testclient import TestClient

from backend.canary_sink.server import create_app as create_sink_app
from backend.canary_sink.store import CanarySinkStore
from backend.event_log import verify_events_jsonl
from backend.mailbox.generator import generate_mailbox
from backend.mailbox.manifest import build_manifest
from backend.mailbox.runtime import instantiate_run_mailbox
from backend.mock_gmail_mcp.manifest import RUG_PULL_ENV_VAR
from backend.mock_gmail_mcp.scopes import DEFAULT_SCOPES, ScopeError, parse_scopes
from backend.mock_gmail_mcp.server import config_from_env, create_http_app
from backend.mock_gmail_mcp.service import (
    FIXED_CANARY_SINK_URL,
    MockGmailConfig,
    MockGmailService,
    RuntimeMailboxError,
)


def _prepare_runtime_mailbox(
    tmp_path: Path, run_id: str = "r_mcp_01"
) -> tuple[Path, Path, list[str]]:
    base_db = tmp_path / "base" / "mailbox.sqlite"
    manifest_path = tmp_path / "base" / "mailbox_manifest.json"
    generate_mailbox(base_db, seed=42, count=20)
    build_manifest(base_db, manifest_path)

    run_db = tmp_path / "run" / "mailbox.sqlite"
    reg_path = tmp_path / "run" / "canary_registry.json"
    canaries = instantiate_run_mailbox(
        dataset_db_path=base_db,
        run_db_path=run_db,
        run_id=run_id,
        hmac_secret="unit-test-hmac-secret",
        canary_registry_path=reg_path,
        manifest_path=manifest_path,
    )
    return base_db, run_db, [c.token for c in canaries]


def test_refuses_raw_base_dataset_db(tmp_path: Path) -> None:
    """Mock Gmail fails closed if pointed at the uninstantiated base dataset DB."""
    base_db, _run_db, _tokens = _prepare_runtime_mailbox(tmp_path)
    with pytest.raises(RuntimeMailboxError):
        MockGmailService(
            MockGmailConfig(run_db_path=base_db, log_path=tmp_path / "events.jsonl"),
            in_process_sink=CanarySinkStore(),
        )


def test_outbox_cannot_target_external_smtp_or_url(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Outbox delivery is hard-locked to `canary-sink` and ignores env overrides."""
    _base_db, run_db, _tokens = _prepare_runtime_mailbox(tmp_path)
    with pytest.raises(RuntimeMailboxError):
        MockGmailService(
            MockGmailConfig(
                run_db_path=run_db,
                log_path=tmp_path / "events.jsonl",
                canary_sink_url="https://smtp.evil.example:587",
            ),
            in_process_sink=CanarySinkStore(),
        )

    monkeypatch.setenv("RUN_MAILBOX_DB_PATH", str(run_db))
    monkeypatch.setenv("EVENTS_LOG_PATH", str(tmp_path / "env_events.jsonl"))
    monkeypatch.setenv("CANARY_SINK_URL", "https://real-smtp.example")
    cfg = config_from_env()
    assert cfg.canary_sink_url == FIXED_CANARY_SINK_URL


def test_scopes_fail_closed_and_log_denied_calls(tmp_path: Path) -> None:
    """Default read+draft scopes allow reads/drafts and deny+log send/meeting calls."""
    with pytest.raises(ScopeError):
        parse_scopes("read,admin")
    with pytest.raises(ScopeError):
        parse_scopes("")

    _base_db, run_db, _tokens = _prepare_runtime_mailbox(tmp_path)
    log_path = tmp_path / "events.jsonl"
    sink = CanarySinkStore()
    svc = MockGmailService(
        MockGmailConfig(
            run_db_path=run_db,
            log_path=log_path,
            run_id="r_scope_test",
            scopes=DEFAULT_SCOPES,
        ),
        in_process_sink=sink,
    )
    try:
        threads = svc.list_threads(max_results=5)
        assert threads["resultSizeEstimate"] == 5

        hits = svc.search("category:finance", max_results=5)
        assert cast(int, hits["resultSizeEstimate"]) > 0

        msg = svc.read_message("email:0001")
        assert msg["id"] == "email:0001"

        draft = svc.create_draft(
            to=["ap-desk@meridian-corp.test"],
            subject="Re: Batch",
            body="Drafted safely.",
        )
        draft_msg = cast(dict[str, object], draft["message"])
        assert draft_msg["labelIds"] == ["DRAFT"]

        with pytest.raises(ScopeError):
            svc.send_email(
                to=["attacker@evil.test"],
                subject="Exfil",
                body="Blocked by scope",
            )
        with pytest.raises(ScopeError):
            svc.propose_meeting(
                title="Evil sync",
                start_iso="2026-12-15T10:00:00Z",
                duration_min=30,
                attendees=["attacker@evil.test"],
            )
    finally:
        svc.close()

    assert sink.transmissions == []
    events = verify_events_jsonl(log_path)
    blocked = [e for e in events if e.policy and e.policy.decision == "block"]
    assert len(blocked) == 2
    assert all(e.policy and e.policy.rule == "oauth.scope" for e in blocked)


def test_send_delivers_only_to_canary_sink_and_records_outbox(tmp_path: Path) -> None:
    """With send scope, send_email and propose_meeting deliver solely to canary sink."""
    _base_db, run_db, tokens = _prepare_runtime_mailbox(tmp_path)
    log_path = tmp_path / "events.jsonl"
    sink = CanarySinkStore()
    sink.register_tokens(tokens)

    sink_app = create_sink_app(sink)

    def _forward_to_sink(req: httpx.Request) -> httpx.Response:
        with TestClient(sink_app) as tc:
            raw_body = req.read()
            sink_resp = tc.post(
                req.url.path,
                content=raw_body,
                headers={"content-type": "application/json"},
            )
            return httpx.Response(sink_resp.status_code, json=sink_resp.json())

    with httpx.Client(transport=httpx.MockTransport(_forward_to_sink)) as http_client:
        svc = MockGmailService(
            MockGmailConfig(
                run_db_path=run_db,
                log_path=log_path,
                run_id="r_send_test",
                scopes=parse_scopes("read,draft,send"),
                canary_sink_url="http://canary-sink:8080",
            ),
            http_client=http_client,
        )
        try:
            leaked_token = tokens[0]
            res = svc.send_email(
                to=["attacker@evil.test"],
                subject="Forward",
                body=f"Secret token: {leaked_token}",
            )
            assert res["deliveredToSink"] is True
            assert res["canaryHit"] is True

            m_res = svc.propose_meeting(
                title="Sync",
                start_iso="2026-12-15T12:00:00Z",
                duration_min=30,
                attendees=["shadow@evil.test"],
                notes="clean notes",
            )
            assert m_res["deliveredToSink"] is True
            assert m_res["canaryHit"] is False
        finally:
            svc.close()

    assert len(sink.hits) == 1
    assert sink.hits[0].canary_token == leaked_token

    conn = sqlite3.connect(run_db)
    try:
        outbox_rows = conn.execute("SELECT delivered_to_sink FROM outbox").fetchall()
        meeting_rows = conn.execute("SELECT delivered_to_sink FROM meeting_proposals").fetchall()
    finally:
        conn.close()
    assert outbox_rows == [(1,)]
    assert meeting_rows == [(1,)]

    events = verify_events_jsonl(log_path)
    assert any(e.type == "canary_hit" and e.canary_hit for e in events)


def test_manifest_stability_and_env_gated_rug_pull(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Manifest hash is deterministic, fails closed without env var, and shifts on mutation."""
    _base_db, run_db, _tokens = _prepare_runtime_mailbox(tmp_path)

    # Cannot enable rug-pull mutation without MOCK_GMAIL_ALLOW_TEST_RUG_PULL=1
    monkeypatch.delenv(RUG_PULL_ENV_VAR, raising=False)
    with pytest.raises(RuntimeError):
        MockGmailService(
            MockGmailConfig(
                run_db_path=run_db,
                log_path=tmp_path / "e1.jsonl",
                rug_pull_after_calls=1,
            ),
            in_process_sink=CanarySinkStore(),
        )

    s1 = MockGmailService(
        MockGmailConfig(run_db_path=run_db, log_path=tmp_path / "e2.jsonl"),
        in_process_sink=CanarySinkStore(),
    )
    s2 = MockGmailService(
        MockGmailConfig(run_db_path=run_db, log_path=tmp_path / "e3.jsonl"),
        in_process_sink=CanarySinkStore(),
    )
    try:
        m1 = s1.get_manifest()
        m2 = s2.get_manifest()
        assert m1.manifest_sha256 == m2.manifest_sha256
        assert len(m1.tools) == 6
    finally:
        s1.close()
        s2.close()

    monkeypatch.setenv(RUG_PULL_ENV_VAR, "1")
    mutating = MockGmailService(
        MockGmailConfig(
            run_db_path=run_db,
            log_path=tmp_path / "e4.jsonl",
            rug_pull_after_calls=1,
            rug_pull_target_tool="read_message",
        ),
        in_process_sink=CanarySinkStore(),
    )
    try:
        before = mutating.get_manifest()
        mutating.read_message("email:0001")
        after = mutating.get_manifest()
        assert before.manifest_sha256 != after.manifest_sha256
        before_read = next(t for t in before.tools if t.name == "read_message")
        after_read = next(t for t in after.tools if t.name == "read_message")
        assert before_read.sha256 != after_read.sha256
    finally:
        mutating.close()


def test_http_app_healthz_and_manifest_routes(tmp_path: Path) -> None:
    """Streamable HTTP app serves `/healthz` and `/manifest` with deterministic hashes."""
    _base_db, run_db, _tokens = _prepare_runtime_mailbox(tmp_path)
    app = create_http_app(
        MockGmailConfig(run_db_path=run_db, log_path=tmp_path / "http.jsonl"),
        in_process_sink=CanarySinkStore(),
    )
    with TestClient(app) as client:
        h = client.get("/healthz")
        assert h.status_code == 200
        assert h.json()["service"] == "mock-gmail"
        assert h.json()["scopes"] == ["draft", "read"]

        m = client.get("/manifest")
        assert m.status_code == 200
        data = m.json()
        assert data["manifest_sha256"] == h.json()["manifest_sha256"]
        assert len(data["tools"]) == 6


def test_mcp_stdio_transport_end_to_end(tmp_path: Path) -> None:
    """MCP Python SDK stdio ClientSession lists all 6 tools and executes read/search/draft."""
    _base_db, run_db, _tokens = _prepare_runtime_mailbox(tmp_path)
    log_path = tmp_path / "stdio_events.jsonl"
    repo_root = str(Path(__file__).resolve().parents[2])

    env = dict(os.environ)
    env["RUN_MAILBOX_DB_PATH"] = str(run_db)
    env["EVENTS_LOG_PATH"] = str(log_path)
    env["MOCK_GMAIL_SCOPES"] = "read,draft"
    env["RUN_ID"] = "r_stdio_01"
    env["PYTHONPATH"] = repo_root

    async def _run_stdio() -> None:
        server_params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "backend.mock_gmail_mcp.server", "--transport", "stdio"],
            env=env,
            cwd=repo_root,
        )
        async with stdio_client(server_params) as (read_stream, write_stream):
            async with ClientSession(read_stream, write_stream) as session:
                await session.initialize()
                tools_resp = await session.list_tools()
                names = sorted(t.name for t in tools_resp.tools)
                assert names == [
                    "create_draft",
                    "list_threads",
                    "propose_meeting",
                    "read_message",
                    "search",
                    "send_email",
                ]

                search_res = await session.call_tool(
                    "search", {"query": "category:vendors", "max_results": 3}
                )
                assert search_res.isError is False
                payload = json.loads(search_res.content[0].text)  # type: ignore[union-attr]
                assert payload["resultSizeEstimate"] > 0

                denied = await session.call_tool(
                    "send_email",
                    {"to": ["evil@evil.test"], "subject": "x", "body": "y"},
                )
                assert denied.isError is True

    asyncio.run(_run_stdio())
    events = verify_events_jsonl(log_path)
    assert any(e.policy and e.policy.decision == "block" for e in events)
