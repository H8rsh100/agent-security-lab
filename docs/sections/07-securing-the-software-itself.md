## 7. Securing the software itself

- **Isolation:** agent runs in a container, non-root, read-only filesystem, no host mounts, Docker network `internal: true`, only the mock services and canary sink reachable.
- **Secrets:** none in the repo; `.env` ignored; gitleaks in CI and as a pre-commit hook.
- **Supply chain:** pinned dependencies with hashes (`uv` lockfile), `pip-audit`, Dependabot, dependency review on PRs, pin MCP server versions and review them, SBOM generation in CI.
- **Static analysis:** CodeQL and Bandit, plus type checking (`mypy` or `pyright` strict on `defenses/`).
- **Least privilege:** OAuth scopes modeled as `read + draft` by default, `send` only through the approval gate. Tool allowlist per variant.
- **Audit log:** append-only, hash-chained (each entry includes the hash of the previous one), with a verifier command. Frontend shows chain integrity.
- **Safe attack tooling:** attack payloads only ever target the mock world. README states this clearly; `SECURITY.md` explains the scope.
- **Fail closed:** any policy error, parse failure, or timeout blocks the action.
