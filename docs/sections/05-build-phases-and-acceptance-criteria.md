## 5. Build phases and acceptance criteria

- **Phase 0 — Scaffold (half a day).** Repo, CI, Docker network with locked egress, pinned deps. Done when: `docker compose up` runs and CI is green on an empty test.
- **Phase 1 — Mock world + v0.** Synthetic mailbox, mock Gmail MCP, naive agent. Done when: `v0` triages 50 seeded emails, drafts replies, proposes meetings, and a benign-utility suite scores it.
- **Phase 2 — Attack suite + baseline.** Six attack classes, promptfoo and pytest harness, canary detection. Done when: `v0` baseline ASR per class is recorded with `N >= 30` runs each and Wilson 95% CIs.
- **Phase 3 — v1 defenses + ablation.** Quarantined reader (no tools) vs privileged actor, recipient allowlist, least-privilege OAuth scopes (read and draft only until approved), approval gate, audit log. Done when: full ablation table exists (each layer alone, and combined) with both ASR and utility.
- **Phase 4 — Adaptive attacker + v2.** Attacker LLM iterates against `v0` and `v1` with feedback from the canary sink. Then `v2`: taint tracking where values derived from untrusted content cannot flow into sensitive arguments (recipient, forward target, attendees) without explicit approval. Done when: you can show an attack that beats `v1` and is deterministically blocked by `v2`, and the adaptive attacker's success curve per variant is plotted.
- **Phase 5 — AgentDojo-style slice.** Port a subset of comparable tasks. Done when: a table lists your numbers next to the benchmark's reporting format.
- **Phase 6 — Demo and writeup.** 2-minute video (`v0` falls, `v1` and `v2` hold), README results table, threat model. Optional: Chaperone as an extra defense variant in the ablation.

The frontend track starts after Phase 2 (once the log contract is stable) and runs in parallel.
