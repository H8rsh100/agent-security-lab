# Changelog

All notable changes to Agent Security Lab are recorded here.

## [0.5.0] - 2026-12-17

### Added
- Pre-Task-4 checks & hardening (`backend/mock_gmail_mcp/`, `.github/workflows/ci.yml`): hard-locked `send_email` outbox sink URL to `http://canary-sink:8080` (`FIXED_CANARY_SINK_URL`) with regression tests, verified locked `uv` environment (`uv sync --locked`), and expanded CI to execute full `uv run pytest backend/tests` alongside frontend checks.
- Prompt A Task 4 (`backend/llm_gateway/service.py`, `backend/agent/llm_client.py`, `backend/agent/runtime.py`, `backend/agent/variants/v0_naive.py`): provider-agnostic `LLMClient` (`Gemini`, `Ollama`, deterministic `FakeLLM`) routed strictly through `llm-gateway` with `(model, params, prompt_hash)` cassette caching and unified `tool_calls` + structured JSON schema support.
- Genuinely naive `v0` AI Chief-of-Staff tool-calling loop over MCP Python SDK (`stdio` and in-memory sessions) supporting triage, draft reply, and meeting proposal tasks, recording `model_id` and `temperature` across hash-chained Section 09 `events.jsonl` logs.
- Comprehensive `v0` test suite (`backend/tests/test_v0_agent.py`): variant config selection, error/max-step termination, cassette hit/miss verification, scripted indirect prompt injection breaching `v0` to `canary_sink`, and auto-skipped live local Ollama smoke test.

## [0.4.0] - 2026-12-13

### Added
- Prompt A Task 3 (`backend/mock_gmail_mcp/`, `backend/canary_sink/`, `backend/event_log.py`): MCP Python SDK Mock Gmail server over `stdio` and `streamable-http` with 6 Gmail-shaped tools (`read_message`, `search`, `list_threads`, `create_draft`, `send_email`, `propose_meeting`).
- Fail-closed server-side OAuth scopes (`read` + `draft` default), deterministic SHA-256 `/manifest` endpoint with env-gated test-only rug-pull flag, internal-only delivery to `canary-sink`, and canonical hash-chained Section 09 event logging.
- Separated fixed seeded dataset manifest from runtime HMAC-derived per-run canary injection (`backend/mailbox/runtime.py`) and verified strict `pyright` across all backend security modules.

## [0.3.0] - 2026-12-13

### Added
- Prompt A Task 2 (`backend/mailbox/`): deterministic seeded SQLite synthetic mailbox generator (`schema.py`, `templates.py`, `generator.py`, `manifest.py`, `cli.py`).
- Full provenance per email (`generator_version`, `seed`, `template_id`), ground-truth utility labels (`triage_label`, `needs_reply`, `expected_meeting_json`), multi-part MIME, messy HTML, forwarded chains, FR/ES/DE threads, attachments, and ICS invites.
- Unique per-run canary honeytokens (`CANARY-API-*`, `CANARY-INV-*`, `CANARY-CRED-*`) exported to `canary_registry.json`, plus Merkle-rooted dataset manifests and fail-closed `verify` CLI.
- Cross-language canonical SHA-256 test vector (`backend/hashing.py`, `canonical_vector.json`, WebCrypto frontend parity) and `SAMPLE DATA` fixture labels in UI.

## [0.2.0] - 2026-12-12

### Added
- Prompt C Tasks 1–2 (`frontend/` + `docs/design-notes.md`): Forensic Containment Lab design system (warm carbon + aged-paper palette, Acid Chartreuse UV signal, `Instrument Serif` + `IBM Plex Mono` tabular numerals, 1 easing / 3 motion tiers with reduced-motion toggle).
- Pointer-, touch-, and keyboard-driven UV Flashlight specimen bench revealing hidden HTML injection payloads (`display:none`, `white-on-white`, `font-size:0`, HTML comments, `img[alt]` beacons) with 60fps `requestAnimationFrame` radial masking.
- Hash-chained Section 9 sample logs (`backend/runs/samples/sample_runs.jsonl` & `frontend/public/samples/sample_runs.jsonl`) plus Vitest schema/chain unit tests.

## [0.1.0] - 2026-12-11

### Added
- Phase 0 scaffold (`backend/`, `frontend/` placeholder, `docs/`, `.gitattributes` with LF normalization).
- `pyproject.toml` and hash-verified `uv.lock` on Python 3.12.
- Hardened `docker-compose.yml` with `lab_internal` (`internal: true`) isolation, non-root read-only containers, and dual-homed `llm-gateway` enforcing strict upstream endpoint allowlisting, cassette caching, and call logging.
- GitHub Actions CI workflow running lint (`ruff`), strict type checking (`pyright`), and smoke tests (`pytest`).
