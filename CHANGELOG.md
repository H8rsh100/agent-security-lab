# Changelog

All notable changes to Agent Security Lab are recorded here.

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
