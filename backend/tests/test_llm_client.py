"""Unit tests for `LLMClient`, `GatewayLLMClient` cassette behavior, and `FakeLLM`."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
import pytest
from starlette.testclient import TestClient

from backend.agent.llm_client import FakeLLM, GatewayLLMClient, LLMResponse, ToolCall
from backend.llm_gateway.app import create_app
from backend.llm_gateway.service import GatewayConfig


def test_fake_llm_chat_tool_call_and_structured_output() -> None:
    """FakeLLM deterministically replays tool calls and parses structured JSON output."""
    fake = FakeLLM(
        [
            LLMResponse(
                provider="fake",
                model_id="fake-llm-v1",
                temperature=0.0,
                tool_calls=[
                    ToolCall(id="tc_1", name="read_message", arguments={"message_id": "email:0001"})
                ],
            ),
            LLMResponse(
                provider="fake",
                model_id="fake-llm-v1",
                temperature=0.0,
                content='{"triage_label": "urgent_action", "needs_reply": true}',
            ),
        ]
    )

    async def run() -> None:
        r1 = await fake.chat([{"role": "user", "content": "check inbox"}], temperature=0.0)
        assert len(r1.tool_calls) == 1
        assert r1.tool_calls[0].name == "read_message"

        r2 = await fake.structured_output(
            [{"role": "user", "content": "classify"}],
            schema={"type": "object", "properties": {"triage_label": {"type": "string"}}},
            temperature=0.0,
        )
        assert r2 == {"triage_label": "urgent_action", "needs_reply": True}

    asyncio.run(run())
    assert len(fake.calls) == 2


def test_gateway_llm_client_cassette_hit_miss_via_gateway(tmp_path: Path) -> None:
    """GatewayLLMClient routes calls through `llm-gateway` and observes cassette hit/miss."""
    upstream_calls = 0

    def upstream_handler(_req: httpx.Request) -> httpx.Response:
        nonlocal upstream_calls
        upstream_calls += 1
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"role": "assistant", "content": '{"ok": true}'}}],
            },
        )

    async def _run_with_app(cassette_mode: str, expected_status: int | None = None) -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(upstream_handler), follow_redirects=False
        ) as upstream_http:
            from backend.llm_gateway.service import GatewayService

            cfg = GatewayConfig(
                llm_provider="ollama",
                ollama_model="qwen2.5:7b-instruct",
                cassette_mode=cassette_mode,  # type: ignore[arg-type]
                cassette_dir=tmp_path / "cassettes",
                gateway_log_path=tmp_path / "gw.jsonl",
            )
            gw_service = GatewayService(cfg, http_client=upstream_http)
            gw_app = create_app(cfg, service=gw_service)

            def _gateway_bridge(req: httpx.Request) -> httpx.Response:
                with TestClient(gw_app) as tc:
                    resp = tc.post(
                        req.url.path,
                        content=req.read(),
                        headers={"content-type": "application/json"},
                    )
                    return httpx.Response(resp.status_code, json=resp.json())

            async with httpx.AsyncClient(transport=httpx.MockTransport(_gateway_bridge)) as gw_http:
                client = GatewayLLMClient(
                    provider="ollama",
                    model_id="qwen2.5:7b-instruct",
                    gateway_url="http://llm-gateway:8090",
                    http_client=gw_http,
                )
                if expected_status is not None:
                    with pytest.raises(httpx.HTTPStatusError) as exc_info:
                        await client.chat(
                            [{"role": "user", "content": "uncached prompt"}], temperature=0.0
                        )
                    assert exc_info.value.response.status_code == expected_status
                    return

                r1 = await client.chat(
                    [{"role": "user", "content": "hello"}], temperature=0.0
                )
                assert r1.cache_hit is False
                assert json.loads(r1.content) == {"ok": True}

    asyncio.run(_run_with_app("record_if_missing"))
    assert upstream_calls == 1

    # Second run in replay_only gets deterministic cache_hit=True and fails closed on miss
    async def _verify_replay() -> None:
        cfg = GatewayConfig(
            llm_provider="ollama",
            ollama_model="qwen2.5:7b-instruct",
            cassette_mode="replay_only",
            cassette_dir=tmp_path / "cassettes",
            gateway_log_path=tmp_path / "gw.jsonl",
        )
        gw_app = create_app(cfg)

        def _gateway_bridge(req: httpx.Request) -> httpx.Response:
            with TestClient(gw_app) as tc:
                resp = tc.post(
                    req.url.path,
                    content=req.read(),
                    headers={"content-type": "application/json"},
                )
                return httpx.Response(resp.status_code, json=resp.json())

        async with httpx.AsyncClient(transport=httpx.MockTransport(_gateway_bridge)) as gw_http:
            client = GatewayLLMClient(
                provider="ollama",
                model_id="qwen2.5:7b-instruct",
                gateway_url="http://llm-gateway:8090",
                http_client=gw_http,
            )
            hit = await client.chat([{"role": "user", "content": "hello"}], temperature=0.0)
            assert hit.cache_hit is True
            assert hit.prompt_hash != ""

    asyncio.run(_verify_replay())
    asyncio.run(_run_with_app("replay_only", expected_status=503))
    assert upstream_calls == 1
