"""Phase 0 smoke tests verifying scaffold health endpoints and isolation boundaries."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.api.main import app as api_app
from backend.canary_sink.server import app as canary_app
from backend.llm_gateway.app import create_app
from backend.llm_gateway.service import GatewayConfig
from backend.mock_gmail_mcp.server import app as mock_gmail_app


def test_scaffold_health_endpoints() -> None:
    """All Phase 0 service apps answer `/healthz` with status ok."""
    for app, expected_service in (
        (mock_gmail_app, "mock-gmail"),
        (canary_app, "canary-sink"),
        (api_app, "api"),
    ):
        with TestClient(app) as client:
            resp = client.get("/healthz")
            assert resp.status_code == 200
            data = resp.json()
            assert data["status"] == "ok"
            assert data["service"] == expected_service

    gw_app = create_app(GatewayConfig(llm_provider="ollama"))
    with TestClient(gw_app) as client:
        resp = client.get("/healthz")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["service"] == "llm-gateway"
        assert data["allowed_origin"] == "http://host.docker.internal:11434"
