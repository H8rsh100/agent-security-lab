"""Phase 0 stub for egress-locked canary sink (full capture implemented in Task 2/Eval)."""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(title="Canary Sink (Phase 0 Scaffold)", version="0.1.0")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Return service readiness for internal lab network checks."""
    return {"status": "ok", "service": "canary-sink"}
