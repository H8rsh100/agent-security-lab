# Agent Security Lab — Workspace Rules

- **Source of truth:** `docs/sections/INDEX.md` and `docs/HANDOFF.md`. Read ONLY the section files named by the current task; never load the full `HANDOFF.md` unless explicitly needed.
- **Mock world only:** Everything runs against a synthetic mailbox and mock Gmail MCP server. Never connect real Gmail, real accounts, or real credentials.
- **Fail closed:** Any policy, verification, or parse error blocks the action.
- **No provider hard-coding:** All LLM calls go through `LLMClient` with cassette caching. Default to local Ollama for tests/dev and Gemini free tier for cloud runs.
- **Honest security claims:** Never claim "secure" without stating the threat model and scope. Deterministic invariants apply only to the policy layer (the LLM is outside the TCB).
- **Task discipline:** Work on ONE task at a time. Run relevant tests, report concise results, and wait before moving to the next task. Never run the full eval matrix or long loops unless asked.
