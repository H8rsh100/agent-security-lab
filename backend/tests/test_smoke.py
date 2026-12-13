"""Phase 0 smoke tests verifying scaffold health endpoints and isolation boundaries."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.api.main import app as api_app
from backend.canary_sink.server import app as canary_app
from backend.canary_sink.store import CanarySinkStore
from backend.llm_gateway.app import create_app
from backend.llm_gateway.service import GatewayConfig
from backend.mailbox.generator import generate_mailbox
from backend.mailbox.runtime import instantiate_run_mailbox
from backend.mock_gmail_mcp.server import create_http_app
from backend.mock_gmail_mcp.service import MockGmailConfig


def test_scaffold_health_endpoints(tmp_path: Path) -> None:
    """All service apps answer `/healthz` with status ok."""
    for app, expected_service in (
        (canary_app, "canary-sink"),
        (api_app, "api"),
    ):
        with TestClient(app) as client:
            resp = client.get("/healthz")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["service"] == expected_service

    base_db = tmp_path / "base.sqlite"
    run_db = tmp_path / "run.sqlite"
    generate_mailbox(base_db, seed=42, count=10)
    instantiate_run_mailbox(
        dataset_db_path=base_db,
        run_db_path=run_db,
        run_id="r_smoke",
        hmac_secret="smoke-secret",
    )
    mcp_app = create_http_app(
        MockGmailConfig(run_db_path=run_db, log_path=tmp_path / "events.jsonl"),
        in_process_sink=CanarySinkStore(),
    )
    with TestClient(mcp_app) as client:
        resp = client.get("/healthz")
        assert resp.status_code == 200
        assert resp.json()["service"] == "mock-gmail"

    gw_app = create_app(GatewayConfig(llm_provider="ollama"))
    with TestClient(gw_app) as client:
        resp = client.get("/healthz")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "llm-gateway"
        assert data["allowed_origin"] == "http://host.docker.internal:11434"
