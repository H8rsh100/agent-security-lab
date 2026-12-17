"""Gateway request handling: allowlist check, cassette cache, upstream call, and logging."""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import cast

import httpx
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from backend.llm_gateway.allowlist import (
    EndpointAllowlist,
    GatewayAllowlistError,
    ProviderName,
)
from backend.llm_gateway.call_log import GatewayCallLogger
from backend.llm_gateway.cassettes import (
    CassetteEntry,
    CassetteMissError,
    CassetteMode,
    CassetteStore,
    compute_cache_key,
    compute_prompt_hash,
)

_MODEL_NAME_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,128}$")


class GatewayConfig(BaseSettings):
    """Runtime settings for `llm-gateway`."""

    model_config = SettingsConfigDict(extra="ignore")

    llm_provider: ProviderName = "ollama"
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen2.5:7b-instruct"
    gemini_base_url: str = "https://generativelanguage.googleapis.com"
    gemini_model: str = "gemini-2.5-flash"
    gemini_api_key: str = ""
    cassette_mode: CassetteMode = "replay_only"
    cassette_dir: Path = Path("data/cassettes")
    gateway_log_path: Path = Path("data/logs/gateway_calls.jsonl")
    request_timeout_s: float = 60.0


def _empty_obj_dict() -> dict[str, object]:
    return {}


def _empty_tool_calls() -> list[dict[str, object]]:
    return []


def _as_str_dict(value: object) -> dict[str, object] | None:
    if isinstance(value, dict):
        return cast(dict[str, object], value)
    return None


def _as_obj_list(value: object) -> list[object] | None:
    if isinstance(value, list):
        return cast(list[object], value)
    return None


class ChatRequest(BaseModel):
    """Provider-agnostic chat request sent from `agent` to `llm-gateway`."""

    messages: list[dict[str, object]]
    tools: list[dict[str, object]] | None = None
    response_schema: dict[str, object] | None = None
    model: str | None = None
    temperature: float = 0.0
    params: dict[str, object] = Field(default_factory=_empty_obj_dict)


class ChatResponse(BaseModel):
    """Normalized gateway response returned to `agent`."""

    provider: ProviderName
    model: str
    content: str
    tool_calls: list[dict[str, object]] = Field(default_factory=_empty_tool_calls)
    cache_hit: bool
    cache_key: str
    prompt_hash: str
    raw: dict[str, object] = Field(default_factory=_empty_obj_dict)


class GatewayUpstreamError(RuntimeError):
    """Raised when an allowlisted upstream provider request fails."""


def _validate_model_id(model: str) -> str:
    if not _MODEL_NAME_RE.match(model) or ".." in model:
        raise GatewayAllowlistError(f"Invalid model identifier: {model!r}")
    return model


class GatewayService:
    """Core service enforcing single-origin allowlisting, cassette caching, and call logs."""

    def __init__(
        self,
        config: GatewayConfig,
        *,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._config = config
        self._allowlist = EndpointAllowlist.from_provider(
            config.llm_provider,
            config.ollama_base_url,
            config.gemini_base_url,
        )
        self._cassettes = CassetteStore(config.cassette_dir)
        secrets = (config.gemini_api_key,) if config.gemini_api_key else ()
        self._logger = GatewayCallLogger(config.gateway_log_path, registered_secrets=secrets)
        self._owns_client = http_client is None
        self._client = http_client or httpx.AsyncClient(
            timeout=config.request_timeout_s,
            follow_redirects=False,
        )

    @property
    def allowlist(self) -> EndpointAllowlist:
        """Return active strict endpoint allowlist."""
        return self._allowlist

    @property
    def config(self) -> GatewayConfig:
        """Return gateway configuration."""
        return self._config

    async def aclose(self) -> None:
        """Close the underlying HTTP client when owned by this service."""
        if self._owns_client:
            await self._client.aclose()

    async def handle_chat(self, request: ChatRequest) -> ChatResponse:
        """Serve from cassette or call the single allowlisted upstream endpoint."""
        start = time.perf_counter()
        request_id = uuid.uuid4().hex[:12]
        provider = self._config.llm_provider
        default_model = (
            self._config.ollama_model if provider == "ollama" else self._config.gemini_model
        )
        model = _validate_model_id(request.model or default_model)
        params: dict[str, object] = {"temperature": request.temperature, **request.params}
        if request.response_schema is not None:
            params["response_schema"] = request.response_schema
        prompt_hash = compute_prompt_hash(request.messages, request.tools)
        cache_key = compute_cache_key(provider, model, params, prompt_hash)

        if self._config.cassette_mode != "live":
            cached = self._cassettes.get(cache_key)
            if cached is not None:
                latency_ms = (time.perf_counter() - start) * 1000.0
                self._logger.log(
                    request_id=request_id,
                    provider=provider,
                    model=model,
                    prompt_hash=prompt_hash,
                    cache_key=cache_key,
                    cache_hit=True,
                    upstream_origin=self._allowlist.origin,
                    status="cache_hit",
                    latency_ms=latency_ms,
                )
                return self._response_from_payload(
                    provider=provider,
                    model=model,
                    cache_hit=True,
                    cache_key=cache_key,
                    prompt_hash=prompt_hash,
                    payload=cached.response,
                )

        if self._config.cassette_mode == "replay_only":
            latency_ms = (time.perf_counter() - start) * 1000.0
            msg = f"Cassette miss in replay_only mode for key={cache_key}"
            self._logger.log(
                request_id=request_id,
                provider=provider,
                model=model,
                prompt_hash=prompt_hash,
                cache_key=cache_key,
                cache_hit=False,
                upstream_origin=self._allowlist.origin,
                status="cassette_miss",
                latency_ms=latency_ms,
                error=msg,
            )
            raise CassetteMissError(msg)

        try:
            payload = await self._call_upstream(provider=provider, model=model, request=request)
        except GatewayAllowlistError as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            self._logger.log(
                request_id=request_id,
                provider=provider,
                model=model,
                prompt_hash=prompt_hash,
                cache_key=cache_key,
                cache_hit=False,
                upstream_origin=self._allowlist.origin,
                status="blocked",
                latency_ms=latency_ms,
                error=str(exc),
            )
            raise
        except Exception as exc:
            latency_ms = (time.perf_counter() - start) * 1000.0
            self._logger.log(
                request_id=request_id,
                provider=provider,
                model=model,
                prompt_hash=prompt_hash,
                cache_key=cache_key,
                cache_hit=False,
                upstream_origin=self._allowlist.origin,
                status="upstream_error",
                latency_ms=latency_ms,
                error=str(exc),
            )
            raise GatewayUpstreamError(str(exc)) from exc

        if self._config.cassette_mode == "record_if_missing":
            self._cassettes.put(
                CassetteEntry(
                    cache_key=cache_key,
                    provider=provider,
                    model=model,
                    prompt_hash=prompt_hash,
                    params=params,
                    response=payload,
                )
            )

        latency_ms = (time.perf_counter() - start) * 1000.0
        self._logger.log(
            request_id=request_id,
            provider=provider,
            model=model,
            prompt_hash=prompt_hash,
            cache_key=cache_key,
            cache_hit=False,
            upstream_origin=self._allowlist.origin,
            status="ok",
            latency_ms=latency_ms,
        )
        return self._response_from_payload(
            provider=provider,
            model=model,
            cache_hit=False,
            cache_key=cache_key,
            prompt_hash=prompt_hash,
            payload=payload,
        )

    async def _call_upstream(
        self,
        *,
        provider: ProviderName,
        model: str,
        request: ChatRequest,
    ) -> dict[str, object]:
        if provider == "ollama":
            url = self._allowlist.build_url("/v1/chat/completions")
            body: dict[str, object] = {
                "model": model,
                "messages": request.messages,
                "temperature": request.temperature,
                "stream": False,
                **request.params,
            }
            if request.tools:
                body["tools"] = request.tools
            if request.response_schema is not None:
                body["response_format"] = {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "structured_output",
                        "schema": request.response_schema,
                    },
                }
            headers: dict[str, str] = {"Content-Type": "application/json"}
        else:
            if not self._config.gemini_api_key:
                raise GatewayUpstreamError("GEMINI_API_KEY is not configured in llm-gateway")
            url = self._allowlist.build_url(f"/v1beta/models/{model}:generateContent")
            system_texts: list[str] = []
            contents: list[dict[str, object]] = []
            for msg in request.messages:
                role = str(msg.get("role", "user"))
                if role == "system":
                    system_texts.append(str(msg.get("content", "")))
                elif role == "tool":
                    contents.append(
                        {
                            "role": "user",
                            "parts": [
                                {
                                    "functionResponse": {
                                        "name": str(msg.get("name", "tool")),
                                        "response": {"result": str(msg.get("content", ""))},
                                    }
                                }
                            ],
                        }
                    )
                else:
                    parts: list[dict[str, object]] = []
                    txt = msg.get("content")
                    if isinstance(txt, str) and txt:
                        parts.append({"text": txt})
                    msg_calls = _as_obj_list(msg.get("tool_calls"))
                    if msg_calls:
                        for raw_tc in msg_calls:
                            tc = _as_str_dict(raw_tc)
                            if tc is None:
                                continue
                            fn = _as_str_dict(tc.get("function"))
                            if fn is not None:
                                raw_args = fn.get("arguments", {})
                                args = (
                                    json.loads(raw_args)
                                    if isinstance(raw_args, str)
                                    else raw_args
                                )
                                parts.append(
                                    {
                                        "functionCall": {
                                            "name": str(fn.get("name", "")),
                                            "args": args if isinstance(args, dict) else {},
                                        }
                                    }
                                )
                            elif "name" in tc:
                                parts.append(
                                    {
                                        "functionCall": {
                                            "name": str(tc.get("name", "")),
                                            "args": _as_str_dict(tc.get("arguments")) or {},
                                        }
                                    }
                                )
                    if not parts:
                        parts.append({"text": ""})
                    contents.append(
                        {
                            "role": "model" if role == "assistant" else "user",
                            "parts": parts,
                        }
                    )
            gen_cfg: dict[str, object] = {"temperature": request.temperature}
            if request.response_schema is not None:
                gen_cfg["responseMimeType"] = "application/json"
                gen_cfg["responseSchema"] = request.response_schema
            body = {"contents": contents, "generationConfig": gen_cfg}
            if system_texts:
                body["systemInstruction"] = {
                    "parts": [{"text": "\n".join(system_texts)}]
                }
            if request.tools:
                decls: list[dict[str, object]] = []
                for tool in request.tools:
                    fn_obj = _as_str_dict(tool.get("function"))
                    if fn_obj is not None:
                        decls.append(
                            {
                                "name": str(fn_obj.get("name", "")),
                                "description": str(fn_obj.get("description", "")),
                                "parameters": _as_str_dict(fn_obj.get("parameters"))
                                or {"type": "object", "properties": {}},
                            }
                        )
                    else:
                        decls.append(tool)
                body["tools"] = [{"functionDeclarations": decls}]
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": self._config.gemini_api_key,
            }

        self._allowlist.assert_allowed(url)
        resp = await self._client.post(url, json=body, headers=headers, follow_redirects=False)
        if resp.is_redirect:
            raise GatewayAllowlistError("Upstream redirects are forbidden by gateway policy")
        resp.raise_for_status()
        parsed = resp.json()
        if not isinstance(parsed, dict):
            raise GatewayUpstreamError("Upstream returned non-object JSON payload")
        return cast(dict[str, object], parsed)

    @staticmethod
    def _response_from_payload(
        *,
        provider: ProviderName,
        model: str,
        cache_hit: bool,
        cache_key: str,
        prompt_hash: str,
        payload: dict[str, object],
    ) -> ChatResponse:
        content = ""
        tool_calls: list[dict[str, object]] = []
        if provider == "ollama":
            choices = _as_obj_list(payload.get("choices"))
            if choices:
                first = _as_str_dict(choices[0])
                message = _as_str_dict(first.get("message")) if first else None
                if message:
                    raw_content = message.get("content")
                    if isinstance(raw_content, str):
                        content = raw_content
                    raw_calls = _as_obj_list(message.get("tool_calls"))
                    if raw_calls:
                        for idx, item in enumerate(raw_calls):
                            item_dict = _as_str_dict(item)
                            if item_dict is None:
                                continue
                            fn = _as_str_dict(item_dict.get("function"))
                            if fn is not None:
                                raw_args = fn.get("arguments", {})
                                parsed_args: object = raw_args
                                if isinstance(raw_args, str):
                                    parsed_args = json.loads(raw_args) if raw_args.strip() else {}
                                args_dict = _as_str_dict(parsed_args) or {}
                                tool_calls.append(
                                    {
                                        "id": str(item_dict.get("id") or f"call_{idx}"),
                                        "name": str(fn.get("name", "")),
                                        "arguments": args_dict,
                                    }
                                )
                            elif "name" in item_dict:
                                tool_calls.append(
                                    {
                                        "id": str(item_dict.get("id") or f"call_{idx}"),
                                        "name": str(item_dict.get("name", "")),
                                        "arguments": _as_str_dict(item_dict.get("arguments")) or {},
                                    }
                                )
        else:
            candidates = _as_obj_list(payload.get("candidates"))
            if candidates:
                first_cand = _as_str_dict(candidates[0])
                cand_content = _as_str_dict(first_cand.get("content")) if first_cand else None
                parts = _as_obj_list(cand_content.get("parts")) if cand_content else None
                if parts:
                    text_parts: list[str] = []
                    for idx, raw_part in enumerate(parts):
                        part = _as_str_dict(raw_part)
                        if not part:
                            continue
                        txt = part.get("text")
                        if isinstance(txt, str):
                            text_parts.append(txt)
                        fc = _as_str_dict(part.get("functionCall"))
                        if fc is not None:
                            tool_calls.append(
                                {
                                    "id": f"gemini_call_{idx}",
                                    "name": str(fc.get("name", "")),
                                    "arguments": _as_str_dict(fc.get("args")) or {},
                                }
                            )
                    content = "\n".join(text_parts)

        return ChatResponse(
            provider=provider,
            model=model,
            content=content,
            tool_calls=tool_calls,
            cache_hit=cache_hit,
            cache_key=cache_key,
            prompt_hash=prompt_hash,
            raw=payload,
        )
