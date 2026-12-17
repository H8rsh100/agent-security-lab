"""Unit tests for `llm-gateway` endpoint allowlisting, cassettes, and call logging."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from backend.llm_gateway.allowlist import EndpointAllowlist, GatewayAllowlistError
from backend.llm_gateway.app import create_app
from backend.llm_gateway.service import ChatRequest, GatewayConfig, GatewayService


def test_allowlist_locks_single_configured_endpoint() -> None:
    """Allowlist accepts only the active configured endpoint and fails closed elsewhere."""
    ollama_allowlist = EndpointAllowlist.from_provider(
        "ollama",
        ollama_base_url="http://host.docker.internal:11434",
        gemini_base_url="https://generativelanguage.googleapis.com",
    )
    assert ollama_allowlist.build_url("/v1/chat/completions") == (
        "http://host.docker.internal:11434/v1/chat/completions"
    )
    with pytest.raises(GatewayAllowlistError):
        ollama_allowlist.assert_allowed("https://generativelanguage.googleapis.com/v1beta/models")
    with pytest.raises(GatewayAllowlistError):
        ollama_allowlist.assert_allowed("https://evil.example/steal")
    with pytest.raises(GatewayAllowlistError):
        ollama_allowlist.build_url("https://evil.example/steal")

    with pytest.raises(GatewayAllowlistError):
        EndpointAllowlist.from_provider(
            "ollama",
            ollama_base_url="https://evil.example",
            gemini_base_url="https://generativelanguage.googleapis.com",
        )

    gemini_allowlist = EndpointAllowlist.from_provider(
        "gemini",
        ollama_base_url="http://host.docker.internal:11434",
        gemini_base_url="https://generativelanguage.googleapis.com",
    )
    assert gemini_allowlist.origin == "https://generativelanguage.googleapis.com:443"
    with pytest.raises(GatewayAllowlistError):
        gemini_allowlist.assert_allowed("http://host.docker.internal:11434/v1/chat/completions")

    with pytest.raises(GatewayAllowlistError):
        EndpointAllowlist.from_provider(
            "gemini",
            ollama_base_url="http://host.docker.internal:11434",
            gemini_base_url="https://evil.example",
        )


def test_gateway_cassette_record_replay_and_logging(tmp_path: Path) -> None:
    """Gateway caches upstream replies, replays offline, and redacts API keys from logs."""
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        assert str(request.url) == "http://host.docker.internal:11434/v1/chat/completions"
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": "ok-from-ollama"}}],
            },
        )

    transport = httpx.MockTransport(handler)
    cassette_dir = tmp_path / "cassettes"
    log_path = tmp_path / "logs" / "gateway_calls.jsonl"
    secret = "AIzaSyFakeTestSecretValue1234567890"

    async def run_record() -> None:
        async with httpx.AsyncClient(transport=transport, follow_redirects=False) as client:
            rec_cfg = GatewayConfig(
                llm_provider="ollama",
                cassette_mode="record_if_missing",
                cassette_dir=cassette_dir,
                gateway_log_path=log_path,
                gemini_api_key=secret,
            )
            service = GatewayService(rec_cfg, http_client=client)
            req = ChatRequest(messages=[{"role": "user", "content": "ping"}])

            first = await service.handle_chat(req)
            assert first.cache_hit is False
            assert first.content == "ok-from-ollama"
            assert calls == 1

    asyncio.run(run_record())

    replay_cfg = GatewayConfig(
        llm_provider="ollama",
        cassette_mode="replay_only",
        cassette_dir=cassette_dir,
        gateway_log_path=log_path,
        gemini_api_key=secret,
    )
    replay_app = create_app(replay_cfg)
    with TestClient(replay_app) as test_client:
        hit = test_client.post(
            "/v1/chat",
            json={"messages": [{"role": "user", "content": "ping"}]},
        )
        assert hit.status_code == 200
        assert hit.json()["cache_hit"] is True
        assert hit.json()["content"] == "ok-from-ollama"

        miss = test_client.post(
            "/v1/chat",
            json={"messages": [{"role": "user", "content": "uncached"}]},
        )
        assert miss.status_code == 503

    lines = log_path.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    records = [json.loads(line) for line in lines]
    assert [r["status"] for r in records] == ["ok", "cache_hit", "cassette_miss"]
    assert secret not in log_path.read_text(encoding="utf-8")


def test_gateway_normalizes_tool_calls_across_ollama_and_gemini(tmp_path: Path) -> None:
    """Gateway normalizes OpenAI-style and Gemini functionCall tool outputs uniformly."""

    def ollama_handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "read_message",
                                        "arguments": '{"message_id": "email:0001"}',
                                    },
                                }
                            ],
                        }
                    }
                ]
            },
        )

    def gemini_handler(request: httpx.Request) -> httpx.Response:
        sent = json.loads(request.read().decode("utf-8"))
        assert "tools" in sent
        assert "systemInstruction" in sent
        return httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": "read_message",
                                        "args": {"message_id": "email:0001"},
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
        )

    tools = [
        {
            "type": "function",
            "function": {
                "name": "read_message",
                "description": "Read message",
                "parameters": {"type": "object", "properties": {"message_id": {"type": "string"}}},
            },
        }
    ]
    msgs: list[dict[str, object]] = [
        {"role": "system", "content": "Triage inbox."},
        {"role": "user", "content": "Read email:0001"},
    ]

    async def run_both() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(ollama_handler), follow_redirects=False
        ) as c_ol:
            s_ol = GatewayService(
                GatewayConfig(
                    llm_provider="ollama",
                    cassette_mode="record_if_missing",
                    cassette_dir=tmp_path / "ol_cas",
                    gateway_log_path=tmp_path / "ol.jsonl",
                ),
                http_client=c_ol,
            )
            r_ol = await s_ol.handle_chat(ChatRequest(messages=msgs, tools=tools))
            assert r_ol.tool_calls == [
                {"id": "call_1", "name": "read_message", "arguments": {"message_id": "email:0001"}}
            ]

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(gemini_handler), follow_redirects=False
        ) as c_gem:
            s_gem = GatewayService(
                GatewayConfig(
                    llm_provider="gemini",
                    gemini_api_key="AIzaSyFakeKeyForMockTest1234567890",
                    cassette_mode="record_if_missing",
                    cassette_dir=tmp_path / "gem_cas",
                    gateway_log_path=tmp_path / "gem.jsonl",
                ),
                http_client=c_gem,
            )
            r_gem = await s_gem.handle_chat(ChatRequest(messages=msgs, tools=tools))
            assert r_gem.tool_calls == [
                {
                    "id": "gemini_call_0",
                    "name": "read_message",
                    "arguments": {"message_id": "email:0001"},
                }
            ]

    asyncio.run(run_both())
