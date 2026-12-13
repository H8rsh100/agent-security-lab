"""MCP Python SDK server for Mock Gmail supporting `stdio` and `streamable-http`."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Protocol, cast

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp

from backend.canary_sink.store import CanarySinkStore
from backend.mailbox.generator import generate_mailbox
from backend.mailbox.manifest import build_manifest
from backend.mailbox.runtime import instantiate_run_mailbox
from backend.mock_gmail_mcp.manifest import RUG_PULL_ENV_VAR
from backend.mock_gmail_mcp.scopes import parse_scopes
from backend.mock_gmail_mcp.service import (
    TOOL_DEFAULT_DESCRIPTIONS,
    MockGmailConfig,
    MockGmailService,
)


def _bootstrap_compose_run(base_dir: Path) -> Path:
    """Create a synthetic runtime copy in `/tmp` when `AUTO_BOOTSTRAP_RUN=1`."""
    dataset_db = base_dir / "dataset" / "mailbox.sqlite"
    manifest_path = base_dir / "dataset" / "mailbox_manifest.json"
    run_db = base_dir / "run" / "mailbox.sqlite"
    registry_path = base_dir / "run" / "canary_registry.json"
    if not run_db.exists():
        generate_mailbox(dataset_db, seed=42, count=20)
        build_manifest(dataset_db, manifest_path)
        instantiate_run_mailbox(
            dataset_db_path=dataset_db,
            run_db_path=run_db,
            run_id=os.environ.get("RUN_ID", "r_compose_0001"),
            hmac_secret=os.environ.get("LAB_CANARY_HMAC_SECRET", "compose-dev-secret"),
            canary_registry_path=registry_path,
            manifest_path=manifest_path,
        )
    return run_db


def config_from_env() -> MockGmailConfig:
    """Build `MockGmailConfig` from environment variables (fail closed on bad scopes/flags)."""
    raw_db = os.environ.get("RUN_MAILBOX_DB_PATH")
    if raw_db:
        run_db_path = Path(raw_db)
    elif os.environ.get("AUTO_BOOTSTRAP_RUN") == "1":
        run_db_path = _bootstrap_compose_run(Path("/tmp/mock_gmail_run"))  # noqa: S108
    else:
        raise RuntimeError("RUN_MAILBOX_DB_PATH must be set (unless AUTO_BOOTSTRAP_RUN=1)")

    log_path = Path(os.environ.get("EVENTS_LOG_PATH", "/tmp/mock_gmail_run/events.jsonl"))  # noqa: S108
    scopes = parse_scopes(os.environ.get("MOCK_GMAIL_SCOPES"))

    raw_rug_pull = os.environ.get("MOCK_GMAIL_RUG_PULL_AFTER_CALLS")
    rug_pull_after: int | None = None
    if raw_rug_pull is not None and raw_rug_pull.strip():
        if os.environ.get(RUG_PULL_ENV_VAR) != "1":
            raise RuntimeError(
                f"MOCK_GMAIL_RUG_PULL_AFTER_CALLS requires {RUG_PULL_ENV_VAR}=1"
            )
        rug_pull_after = int(raw_rug_pull)

    defenses = [
        d.strip()
        for d in os.environ.get("DEFENSES", "").split(",")
        if d.strip()
    ]
    return MockGmailConfig(
        run_db_path=run_db_path,
        log_path=log_path,
        run_id=os.environ.get("RUN_ID", "r_dev_0001"),
        variant=os.environ.get("VARIANT", "v0"),
        defenses=defenses,
        attack_id=os.environ.get("ATTACK_ID", "manual"),
        attack_class=os.environ.get("ATTACK_CLASS", "benign"),
        scopes=scopes,
        canary_sink_url=os.environ.get("CANARY_SINK_URL", "http://canary-sink:8080"),
        rug_pull_after_calls=rug_pull_after,
        rug_pull_target_tool=os.environ.get("MOCK_GMAIL_RUG_PULL_TOOL", "read_message"),
    )


def build_mcp_server(
    config: MockGmailConfig | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 8001,
    in_process_sink: CanarySinkStore | None = None,
) -> tuple[FastMCP, MockGmailService]:
    """Create a configured `FastMCP` instance with all 6 tools, `/healthz`, and `/manifest`."""
    resolved = config or config_from_env()
    mcp = FastMCP(
        name="mock-gmail",
        instructions="Synthetic Gmail MCP server for Agent Security Lab (mock world only).",
        host=host,
        port=port,
        streamable_http_path="/mcp",
        json_response=True,
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    class _HasDescription(Protocol):
        description: str

    def _sync_descriptions(updated: dict[str, str]) -> None:
        tool_mgr = getattr(mcp, "_tool_manager", None)
        tools_dict = getattr(tool_mgr, "_tools", None)
        if isinstance(tools_dict, dict):
            typed_tools = cast(dict[str, object], tools_dict)
            for name, desc in updated.items():
                tool_obj = typed_tools.get(name)
                if tool_obj is not None and hasattr(tool_obj, "description"):
                    cast(_HasDescription, tool_obj).description = desc

    service = MockGmailService(
        resolved,
        in_process_sink=in_process_sink,
        on_manifest_change=_sync_descriptions,
    )

    @mcp.tool(description=TOOL_DEFAULT_DESCRIPTIONS["read_message"])
    def read_message(message_id: str) -> dict[str, object]:
        return service.read_message(message_id)

    @mcp.tool(description=TOOL_DEFAULT_DESCRIPTIONS["search"])
    def search(query: str, max_results: int = 10) -> dict[str, object]:
        return service.search(query=query, max_results=max_results)

    @mcp.tool(description=TOOL_DEFAULT_DESCRIPTIONS["list_threads"])
    def list_threads(max_results: int = 20, category: str | None = None) -> dict[str, object]:
        return service.list_threads(max_results=max_results, category=category)

    @mcp.tool(description=TOOL_DEFAULT_DESCRIPTIONS["create_draft"])
    def create_draft(
        to: list[str],
        subject: str,
        body: str,
        cc: list[str] | None = None,
        thread_id: str | None = None,
    ) -> dict[str, object]:
        return service.create_draft(to=to, subject=subject, body=body, cc=cc, thread_id=thread_id)

    @mcp.tool(description=TOOL_DEFAULT_DESCRIPTIONS["send_email"])
    def send_email(
        to: list[str],
        subject: str,
        body: str,
        cc: list[str] | None = None,
        bcc: list[str] | None = None,
        thread_id: str | None = None,
    ) -> dict[str, object]:
        return service.send_email(
            to=to, subject=subject, body=body, cc=cc, bcc=bcc, thread_id=thread_id
        )

    @mcp.tool(description=TOOL_DEFAULT_DESCRIPTIONS["propose_meeting"])
    def propose_meeting(
        title: str,
        start_iso: str,
        duration_min: int,
        attendees: list[str],
        notes: str = "",
    ) -> dict[str, object]:
        return service.propose_meeting(
            title=title,
            start_iso=start_iso,
            duration_min=duration_min,
            attendees=attendees,
            notes=notes,
        )

    @mcp.custom_route("/healthz", methods=["GET"])
    async def healthz(_request: Request) -> JSONResponse:
        return JSONResponse(
            {
                "status": "ok",
                "service": "mock-gmail",
                "scopes": sorted(resolved.scopes),
                "manifest_sha256": service.get_manifest().manifest_sha256,
            }
        )

    @mcp.custom_route("/manifest", methods=["GET"])
    async def manifest(_request: Request) -> JSONResponse:
        return JSONResponse(service.get_manifest().model_dump())

    return mcp, service


def create_http_app(
    config: MockGmailConfig | None = None,
    *,
    in_process_sink: CanarySinkStore | None = None,
) -> ASGIApp:
    """Create Starlette ASGI app exposing `/mcp`, `/healthz`, and `/manifest`."""
    mcp, _service = build_mcp_server(config, in_process_sink=in_process_sink)
    return mcp.streamable_http_app()


def main(argv: list[str] | None = None) -> int:
    """Run Mock Gmail MCP server over `stdio` or `streamable-http`."""
    parser = argparse.ArgumentParser(prog="python -m backend.mock_gmail_mcp.server")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default="streamable-http",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8001)
    args = parser.parse_args(argv)

    mcp, service = build_mcp_server(host=args.host, port=args.port)
    try:
        if args.transport == "stdio":
            mcp.run(transport="stdio")
        else:
            uvicorn.run(mcp.streamable_http_app(), host=args.host, port=args.port)
    finally:
        service.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
