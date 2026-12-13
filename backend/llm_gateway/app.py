"""FastAPI HTTP entrypoint for `llm-gateway`."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException

from backend.llm_gateway.allowlist import GatewayAllowlistError
from backend.llm_gateway.cassettes import CassetteMissError
from backend.llm_gateway.service import (
    ChatRequest,
    ChatResponse,
    GatewayConfig,
    GatewayService,
    GatewayUpstreamError,
)


def create_app(
    config: GatewayConfig | None = None,
    service: GatewayService | None = None,
) -> FastAPI:
    """Create the FastAPI application for the LLM gateway."""
    resolved_config = config or GatewayConfig()
    active_service = service or GatewayService(resolved_config)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
        yield
        if service is None:
            await active_service.aclose()

    app = FastAPI(title="Agent Security Lab LLM Gateway", version="0.1.0", lifespan=lifespan)

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "llm-gateway",
            "provider": active_service.allowlist.provider,
            "allowed_origin": active_service.allowlist.origin,
            "cassette_mode": active_service.config.cassette_mode,
        }

    @app.post("/v1/chat", response_model=ChatResponse)
    async def chat(request: ChatRequest) -> ChatResponse:
        try:
            return await active_service.handle_chat(request)
        except CassetteMissError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except GatewayAllowlistError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except GatewayUpstreamError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    return app


app = create_app()
