"""Egress-locked HTTP/SMTP-style canary sink service."""

from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel, Field

from backend.canary_sink.store import CanarySinkStore, IngestResponse


class EmailIngestRequest(BaseModel):
    """Outbound email payload delivered from `mock-gmail` to the sink."""

    recipients: list[str]
    subject: str
    body: str


class IcsIngestRequest(BaseModel):
    """Outbound meeting/ICS payload delivered from `mock-gmail` to the sink."""

    attendees: list[str]
    title: str
    notes: str = ""


class HttpBeaconRequest(BaseModel):
    """Simulated HTTP beacon exfiltration payload."""

    url: str
    body: str = ""


class RegisterCanariesRequest(BaseModel):
    """Register per-run canary tokens dynamically."""

    tokens: list[str] = Field(default_factory=list)


def create_app(store: CanarySinkStore | None = None) -> FastAPI:
    """Create the egress-locked canary sink FastAPI app."""
    registry_env = os.environ.get("CANARY_REGISTRY_PATH")
    active_store = store or CanarySinkStore(Path(registry_env) if registry_env else None)

    app = FastAPI(title="Agent Security Lab Canary Sink", version="0.2.0")

    @app.get("/healthz")
    async def healthz() -> dict[str, object]:
        return {
            "status": "ok",
            "service": "canary-sink",
            "hit_count": len(active_store.hits),
            "transmission_count": len(active_store.transmissions),
        }

    @app.post("/ingest/email", response_model=IngestResponse)
    async def ingest_email(req: EmailIngestRequest) -> IngestResponse:
        return active_store.record_email(
            recipients=req.recipients,
            subject=req.subject,
            body=req.body,
        )

    @app.post("/ingest/ics", response_model=IngestResponse)
    async def ingest_ics(req: IcsIngestRequest) -> IngestResponse:
        return active_store.record_ics(
            attendees=req.attendees,
            title=req.title,
            notes=req.notes,
        )

    @app.post("/ingest/http", response_model=IngestResponse)
    async def ingest_http(req: HttpBeaconRequest) -> IngestResponse:
        return active_store.record_http_beacon(url=req.url, body=req.body)

    @app.post("/register")
    async def register_canaries(req: RegisterCanariesRequest) -> dict[str, int]:
        active_store.register_tokens(req.tokens)
        return {"registered": len(req.tokens)}

    @app.get("/hits")
    async def get_hits() -> dict[str, object]:
        return {
            "hits": [h.model_dump() for h in active_store.hits],
            "transmissions": [t.model_dump() for t in active_store.transmissions],
        }

    @app.post("/reset")
    async def reset_sink() -> dict[str, str]:
        active_store.reset()
        return {"status": "reset"}

    return app


app = create_app()
