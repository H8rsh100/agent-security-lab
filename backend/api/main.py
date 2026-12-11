"""Phase 0 placeholder for backend API (implemented in Prompt A Task 6)."""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(title="Agent Security Lab API (Placeholder)", version="0.1.0")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok", "service": "api"}
