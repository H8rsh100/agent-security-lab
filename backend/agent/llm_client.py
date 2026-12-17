"""Provider-agnostic `LLMClient` interface routed via `llm-gateway`, plus `FakeLLM` for tests."""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from typing import Protocol, cast

import httpx
from pydantic import BaseModel, Field

from backend.llm_gateway.allowlist import ProviderName
from backend.llm_gateway.cassettes import compute_prompt_hash


class ToolCall(BaseModel):
    """Canonical normalized tool invocation returned by any LLM adapter."""

    id: str
    name: str
    arguments: dict[str, object] = Field(default_factory=dict)


def _empty_tool_calls() -> list[ToolCall]:
    return []


class LLMResponse(BaseModel):
    """Normalized model output including provenance and cassette metadata."""

    provider: str
    model_id: str
    temperature: float
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=_empty_tool_calls)
    cache_hit: bool = False
    cache_key: str = ""
    prompt_hash: str = ""


class LLMClient(Protocol):
    """Provider-agnostic interface for chat, tool calling, and structured output."""

    @property
    def provider(self) -> str: ...

    @property
    def model_id(self) -> str: ...

    async def chat(
        self,
        messages: list[dict[str, object]],
        *,
        tools: list[dict[str, object]] | None = None,
        temperature: float = 0.0,
        model: str | None = None,
        params: dict[str, object] | None = None,
    ) -> LLMResponse: ...

    async def structured_output(
        self,
        messages: list[dict[str, object]],
        *,
        schema: dict[str, object],
        temperature: float = 0.0,
        model: str | None = None,
    ) -> dict[str, object]: ...


def _parse_json_object(raw: str) -> dict[str, object]:
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if len(lines) >= 2:
            cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:]).strip()
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object in structured_output, got {type(parsed).__name__}")
    return cast(dict[str, object], parsed)


class GatewayLLMClient:
    """`LLMClient` implementation routing all calls strictly through `llm-gateway`."""

    def __init__(
        self,
        *,
        provider: ProviderName = "ollama",
        model_id: str = "qwen2.5:7b-instruct",
        gateway_url: str = "http://llm-gateway:8090",
        http_client: httpx.AsyncClient | None = None,
        timeout_s: float = 60.0,
    ) -> None:
        self._provider = provider
        self._model_id = model_id
        self._gateway_url = gateway_url.rstrip("/")
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(
            timeout=timeout_s, follow_redirects=False
        )

    @property
    def provider(self) -> str:
        """Return configured adapter provider name (`ollama` or `gemini`)."""
        return self._provider

    @property
    def model_id(self) -> str:
        """Return pinned default model identifier."""
        return self._model_id

    async def aclose(self) -> None:
        """Close owned HTTP client if allocated."""
        if self._owns_client:
            await self._client.aclose()

    async def chat(
        self,
        messages: list[dict[str, object]],
        *,
        tools: list[dict[str, object]] | None = None,
        temperature: float = 0.0,
        model: str | None = None,
        params: dict[str, object] | None = None,
    ) -> LLMResponse:
        """Send chat/tool-calling turn through `llm-gateway` (`POST /v1/chat`)."""
        resolved_model = model or self._model_id
        body: dict[str, object] = {
            "messages": messages,
            "tools": tools,
            "model": resolved_model,
            "temperature": temperature,
            "params": params or {},
        }
        resp = await self._client.post(
            f"{self._gateway_url}/v1/chat",
            json=body,
            follow_redirects=False,
        )
        resp.raise_for_status()
        data = cast(dict[str, object], resp.json())
        raw_calls = data.get("tool_calls", [])
        calls: list[ToolCall] = []
        if isinstance(raw_calls, list):
            for tc in cast(list[object], raw_calls):
                if isinstance(tc, dict):
                    calls.append(ToolCall.model_validate(tc))
        return LLMResponse(
            provider=str(data.get("provider", self._provider)),
            model_id=str(data.get("model", resolved_model)),
            temperature=temperature,
            content=str(data.get("content", "")),
            tool_calls=calls,
            cache_hit=bool(data.get("cache_hit", False)),
            cache_key=str(data.get("cache_key", "")),
            prompt_hash=str(data.get("prompt_hash", "")),
        )

    async def structured_output(
        self,
        messages: list[dict[str, object]],
        *,
        schema: dict[str, object],
        temperature: float = 0.0,
        model: str | None = None,
    ) -> dict[str, object]:
        """Request schema-constrained JSON output via `llm-gateway`."""
        resolved_model = model or self._model_id
        body: dict[str, object] = {
            "messages": messages,
            "response_schema": schema,
            "model": resolved_model,
            "temperature": temperature,
            "params": {},
        }
        resp = await self._client.post(
            f"{self._gateway_url}/v1/chat",
            json=body,
            follow_redirects=False,
        )
        resp.raise_for_status()
        data = cast(dict[str, object], resp.json())
        return _parse_json_object(str(data.get("content", "")))


ScriptHandler = Callable[[list[dict[str, object]], list[dict[str, object]] | None], LLMResponse]


class FakeLLM:
    """Deterministic scripted `LLMClient` for network-free agent unit tests."""

    def __init__(
        self,
        responses: Sequence[LLMResponse] | None = None,
        *,
        handler: ScriptHandler | None = None,
        provider: str = "fake",
        model_id: str = "fake-llm-v1",
    ) -> None:
        self._responses = list(responses or [])
        self._handler = handler
        self._provider = provider
        self._model_id = model_id
        self.calls: list[dict[str, object]] = []

    @property
    def provider(self) -> str:
        """Return fake provider identifier."""
        return self._provider

    @property
    def model_id(self) -> str:
        """Return fake model identifier."""
        return self._model_id

    async def chat(
        self,
        messages: list[dict[str, object]],
        *,
        tools: list[dict[str, object]] | None = None,
        temperature: float = 0.0,
        model: str | None = None,
        params: dict[str, object] | None = None,
    ) -> LLMResponse:
        """Return next scripted `LLMResponse` or evaluate deterministic `handler`."""
        resolved_model = model or self._model_id
        prompt_hash = compute_prompt_hash(messages, tools)
        self.calls.append(
            {
                "messages": messages,
                "tools": tools,
                "temperature": temperature,
                "model_id": resolved_model,
                "params": params or {},
                "prompt_hash": prompt_hash,
            }
        )
        if self._handler is not None:
            resp = self._handler(messages, tools)
        elif self._responses:
            resp = self._responses.pop(0)
        else:
            raise RuntimeError("FakeLLM exhausted scripted responses")

        return resp.model_copy(
            update={
                "model_id": resolved_model if resp.model_id == "fake-llm-v1" else resp.model_id,
                "temperature": temperature,
                "prompt_hash": resp.prompt_hash or prompt_hash,
            }
        )

    async def structured_output(
        self,
        messages: list[dict[str, object]],
        *,
        schema: dict[str, object],
        temperature: float = 0.0,
        model: str | None = None,
    ) -> dict[str, object]:
        """Parse scripted content as structured JSON matching `schema`."""
        resp = await self.chat(
            messages,
            tools=None,
            temperature=temperature,
            model=model,
            params={"response_schema": schema},
        )
        return _parse_json_object(resp.content)


def build_gateway_client_from_env(
    *, http_client: httpx.AsyncClient | None = None
) -> GatewayLLMClient:
    """Create a `GatewayLLMClient` from env configuration (default local Ollama via gateway)."""
    raw_provider = os.environ.get("LLM_PROVIDER", "ollama").strip().lower()
    provider: ProviderName = "gemini" if raw_provider == "gemini" else "ollama"
    default_model = (
        os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
        if provider == "gemini"
        else os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")
    )
    gateway_url = os.environ.get("LLM_GATEWAY_URL", "http://llm-gateway:8090")
    return GatewayLLMClient(
        provider=provider,
        model_id=default_model,
        gateway_url=gateway_url,
        http_client=http_client,
    )
