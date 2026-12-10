## 15. Scope control (so this stays finishable)

- **Must:** sections 1–12 core, signed manifests, canaries and honeytool, MCP tool-hash pinning, CI-generated results with Merkle root, held-out attack families.
- **Should:** Pareto frontier, adaptive attacker curves, cross-thread and memory-poisoning attack classes, `lab verify`.
- **Stretch:** TLA+/Alloy model, InboxBench adapter, local fine-tuned injection classifier with ML-BOM, technical report.

### Prompt D — Integrity and security-hardening agent

You are hardening "Agent Security Lab" against poisoning, supply-chain attacks and leakage. Read `docs/HANDOFF.md` sections 7, 9, 13, 14, and 15.

Rules:
- Claims must be testable. Every control gets a test that fails when the control is removed.
- Do not claim absolute guarantees. The LLM is outside the trusted computing base; guarantees apply to the deterministic policy layer.
- Fail closed on any verification error.

Tasks, in order (Must tier first):
1. Dataset manifests with Merkle roots for mailbox, attack corpus, utility suite; CI verification step.
2. Dev vs held-out attack-family split with a contamination check (hash dedupe across splits).
3. MCP tool pinning: hash tool names/descriptions/schemas at approval; block and log on change; add a mutating-tool-description attack case.
4. Honeytokens in the mailbox and a decoy honeytool; any use is logged as a compromise event.
5. Output scanner for URL/image beacons; per-thread fresh-context isolation with minimal capability sets; cross-thread and memory-poisoning attack classes.
6. Log redaction + secret-pattern rejection in the logger.
7. CI: actions pinned by SHA, least-privilege token, build provenance attestation, signed artifacts, results table generated from signed run artifacts, Merkle root published.
8. `lab verify` CLI recomputing ASR/CI from raw logs and checking hash chain + root.
9. Stretch: Hypothesis stateful tests for the `v2` invariant; optional TLA+/Alloy model; ML-BOM and `safetensors`-only policy if a local classifier is added.

Show passing tests and one intentionally broken control per task proving the test catches it.
