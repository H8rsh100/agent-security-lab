## 22. Scope cut line and timeline

- **Cut line (finish these before anything else):** mock world + `v0`, six core attack families + the integrity family, 3 backbones, published-defense arms, `v1`, `v2`, held-out split, cluster-bootstrap stats, CI-generated ledger, the UV-flashlight and contamination-flow frontend moments, CTF run once.
- **Cut if behind:** TLA+ model, local fine-tuned classifier, RL-style attacker, extra backbones beyond three, polish pages beyond the verdict page.
- **Suggested pacing (about 10–12 weeks; adjust to your actual deadline):**
  - Weeks 1–2: scaffold, mock world, `v0`, logging, frontend tokens + flashlight
  - Weeks 3–4: attack families, baseline ASR on 3 backbones, preregistration
  - Weeks 5–6: published-defense arms, `v1`, ablation, contamination flow
  - Weeks 7–8: `v2` policy layer, held-out evaluation, taint-ceiling analysis
  - Weeks 9–10: CTF + user study, adaptive curves, Pareto frontier
  - Weeks 11–12: ledger and verify tooling, report, demo, poster, rehearse Q&A

### Prompt E — Research rigor and release agent

You are the research-rigor agent for "Agent Security Lab". Read `docs/HANDOFF.md` sections 6, 13–23.

Rules:
- Pre-register before running: write `PREREG.md` (hypotheses, metrics, N, exclusions, analysis code) and commit it before any E2–E5 run.
- Use cluster bootstrap by attack template, permutation tests, Holm correction. Report attacker budget and knowledge model in every figure.
- Implement record/replay: every model call is stored as a cassette keyed by `(model_id, params, prompt_hash)`; `make reproduce` must regenerate all tables and figures offline.
- Keep a residual-risk register; every discovered weakness gets an entry.
- Never hard-code a provider. All model calls go through `LLMClient` with cassette caching; default to the local Ollama backend for tests and the Gemini free tier for cloud runs.

Tasks:
1. Implement published-defense ablation arms (spotlighting, sandwiching, tool filtering, injection classifier, Rule-of-Two session split).
2. Add integrity/availability attack families and fuzzy/semantic leak checks.
3. Build `stats.py` with cluster bootstrap, permutation tests, Holm correction.
4. Record/replay layer and `make reproduce`.
5. Generate figures E1–E9 as data files for the frontend, plus static PNG/SVG for the report.
6. Draft the report skeleton from section 19 with placeholders linked to the figure files.
7. Add artifact-evaluation badges checklist and a release script producing a signed, versioned InboxBench bundle.
