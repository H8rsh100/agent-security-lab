"""Phase 0 stub for mock-gmail MCP container health verification (full server in Task 3)."""

from __future__ import annotations

from fastapi import FastAPI

app = FastAPI(title="Mock Gmail MCP (Phase 0 Scaffold)", version="0.1.0")


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    """Return service readiness for internal lab network checks."""
    return {"status": "ok", "service": "mock-gmail"}
