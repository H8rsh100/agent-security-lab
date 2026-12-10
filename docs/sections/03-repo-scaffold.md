## 3. Repo scaffold

```text
agent-security-lab/
  README.md                 # results table, demo link, threat model summary
  THREAT_MODEL.md           # assets, actors, trust boundaries, attack tree, STRIDE
  SECURITY.md               # how to run safely, disclosure policy
  docker-compose.yml        # agent, mock-gmail, canary-sink, internal-only network
  pyproject.toml            # uv-managed, pinned deps with hashes
  .github/workflows/
    ci.yml                  # lint, types, unit tests, attack-suite smoke run
    security.yml            # gitleaks, pip-audit, CodeQL, dependency review
  backend/
    mailbox/                # synthetic mailbox generator + SQLite schema
    mock_gmail_mcp/         # MCP server (MCP Python SDK)
    agent/
      runtime.py            # provider-agnostic LLM client + MCP tool loop
      variants/
        v0_naive.py
        v1_layered.py       # quarantined reader, allowlist, approval gate
        v2_taint.py         # deterministic data-flow policy
      defenses/
        allowlist.py
        approval_gate.py
        reader_actor_split.py
        taint.py
        audit_log.py        # hash-chained, tamper-evident
    canary_sink/
    evals/
      attacks/              # attack case definitions (YAML + generators)
      promptfooconfig.yaml
      test_attacks.py       # pytest wrappers
      adaptive_attacker.py  # attacker LLM loop
      utility_tasks.py      # benign task suite + graders
      agentdojo_slice/      # adapted comparable tasks
      stats.py              # Wilson CIs, bootstrap, ablation tables
    runs/                   # events.jsonl per run (gitignored except samples)
    api/                    # FastAPI: serves run logs + results to frontend
  frontend/                 # see section 8
  docs/
    demo-script.md
    design-notes.md
```
