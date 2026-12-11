## 7. Securing the software itself

- **Isolation:** `agent`, `mock-gmail`, and `canary-sink` run in non-root, read-only containers with no host mounts on a Docker network with `internal: true`. Only `llm-gateway` (also non-root and read-only) sits on both `lab_internal` and an external egress network, strictly allowlisted to the configured model endpoint (Gemini API or host Ollama via `host.docker.internal`). Provider keys reside only in `llm-gateway`, never in the `agent` container.
- **Secrets:** none in the repo; `.env` ignored; gitleaks in CI and as a pre-commit hook.
- **Supply chain:** pinned dependencies with hashes (`uv` lockfile), `pip-audit`, Dependabot, dependency review on PRs, pin MCP server versions and review them, SBOM generation in CI.
- **Static analysis:** CodeQL and Bandit, plus type checking (`mypy` or `pyright` strict on `defenses/`).
- **Least privilege:** OAuth scopes modeled as `read + draft` by default, `send` only through the approval gate. Tool allowlist per variant.
- **Audit log:** append-only, hash-chained (each entry includes the hash of the previous one), with a verifier command. Frontend shows chain integrity.
- **Safe attack tooling:** attack payloads only ever target the mock world. README states this clearly; `SECURITY.md` explains the scope.
- **Fail closed:** any policy error, parse failure, or timeout blocks the action.
