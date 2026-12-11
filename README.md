# Agent Security Lab

> **Measured under this threat model — synthetic world only.** All emails, accounts, OAuth scopes, and exfiltration targets in this repository are synthetic. Never connect a real mailbox or real credentials.

*I measured how far each defense layer actually gets you against an adaptive attacker, and where deterministic enforcement (taint tracking) beats LLM-based filtering.*

## Architecture (Phase 0 Scaffold)

- `mock-gmail`: synthetic mailbox & mock Gmail MCP service on `lab_internal` (`internal: true`).
- `canary-sink`: egress-locked HTTP/SMTP sink on `lab_internal` that captures attempted exfiltration.
- `agent`: isolated runtime on `lab_internal` ONLY; talks to LLMs solely through `llm-gateway` and holds zero provider API keys.
- `llm-gateway`: the single dual-homed container bridging `lab_internal` and `gateway_egress`, strictly allowlisted to the configured model endpoint (`Gemini` or host `Ollama` via `host.docker.internal`), enforcing deterministic cassette caching and call logging.

## Quickstart (Phase 0)

```bash
uv sync --locked
uv run ruff check backend
uv run pyright
uv run pytest
docker compose config
```

## Status

- [x] Phase 0 (Task 1): Repo scaffold, `uv` lockfile, egress-isolated `docker-compose.yml` with allowlisted `llm-gateway`, lint + smoke tests in CI.
- [ ] Phase 1+: Synthetic mailbox, mock Gmail MCP server, `v0` naive baseline, `v1`/`v2` defenses, eval suite, and forensic UI.
