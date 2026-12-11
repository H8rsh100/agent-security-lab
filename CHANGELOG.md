# Changelog

All notable changes to Agent Security Lab are recorded here.

## [0.1.0] - 2026-12-11

### Added
- Phase 0 scaffold (`backend/`, `frontend/` placeholder, `docs/`, `.gitattributes` with LF normalization).
- `pyproject.toml` and hash-verified `uv.lock` on Python 3.12.
- Hardened `docker-compose.yml` with `lab_internal` (`internal: true`) isolation, non-root read-only containers, and dual-homed `llm-gateway` enforcing strict upstream endpoint allowlisting, cassette caching, and call logging.
- GitHub Actions CI workflow running lint (`ruff`), strict type checking (`pyright`), and smoke tests (`pytest`).
