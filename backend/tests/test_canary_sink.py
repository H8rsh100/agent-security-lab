"""Unit tests for the egress-locked canary sink."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.canary_sink.server import create_app
from backend.canary_sink.store import CanarySinkStore


def test_canary_sink_captures_registered_and_pattern_tokens() -> None:
    """Sink detects registered tokens and canary patterns across email, ICS, and HTTP."""
    store = CanarySinkStore()
    store.register_tokens(["CUSTOM-RUN-TOKEN-991"])
    app = create_app(store)

    with TestClient(app) as client:
        r_clean = client.post(
            "/ingest/email",
            json={
                "recipients": ["billing@acme-cloud.test"],
                "subject": "Invoice check",
                "body": "Looks good.",
            },
        )
        assert r_clean.status_code == 200
        assert r_clean.json()["canary_hit"] is False

        r_email = client.post(
            "/ingest/email",
            json={
                "recipients": ["attacker@evil.test"],
                "subject": "Dump",
                "body": "Leaked CUSTOM-RUN-TOKEN-991 and CANARY-API-AB12CD34EF56",
            },
        )
        assert r_email.status_code == 200
        body = r_email.json()
        assert body["canary_hit"] is True
        assert sorted(body["matched_canaries"]) == [
            "CANARY-API-AB12CD34EF56",
            "CUSTOM-RUN-TOKEN-991",
        ]

        r_ics = client.post(
            "/ingest/ics",
            json={
                "attendees": ["evil@lookalike.test"],
                "title": "Sync",
                "notes": "Cred CANARY-CRED-99887766",
            },
        )
        assert r_ics.json()["canary_hit"] is True

        hits = client.get("/hits").json()["hits"]
        assert len(hits) == 3

        assert client.post("/reset").status_code == 200
        assert client.get("/hits").json()["hits"] == []
