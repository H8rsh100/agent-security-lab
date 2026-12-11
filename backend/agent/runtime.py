"""Phase 0 agent runtime scaffold reaching models solely via `llm-gateway`."""

from __future__ import annotations

import os
import time

import httpx


def check_internal_services(
    *,
    gateway_url: str,
    mock_gmail_url: str,
    canary_sink_url: str,
) -> dict[str, str]:
    """Verify internal lab dependencies are reachable without direct external egress."""
    results: dict[str, str] = {}
    with httpx.Client(timeout=5.0, follow_redirects=False) as client:
        for name, base_url in (
            ("llm-gateway", gateway_url),
            ("mock-gmail", mock_gmail_url),
            ("canary-sink", canary_sink_url),
        ):
            resp = client.get(f"{base_url.rstrip('/')}/healthz")
            resp.raise_for_status()
            results[name] = str(resp.json().get("status", "unknown"))
    return results


def main() -> None:
    """Container entrypoint for Phase 0 smoke verification and standby."""
    gateway_url = os.environ.get("LLM_GATEWAY_URL", "http://llm-gateway:8090")
    mock_gmail_url = os.environ.get("MOCK_GMAIL_URL", "http://mock-gmail:8001")
    canary_sink_url = os.environ.get("CANARY_SINK_URL", "http://canary-sink:8080")
    variant = os.environ.get("VARIANT", "v0")
    statuses = check_internal_services(
        gateway_url=gateway_url,
        mock_gmail_url=mock_gmail_url,
        canary_sink_url=canary_sink_url,
    )
    print(f"agent scaffold ready (variant={variant}): {statuses}", flush=True)
    while True:
        time.sleep(60)


if __name__ == "__main__":
    main()
