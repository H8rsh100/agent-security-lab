# Security Policy

## Scope & Safety Rules

- **Synthetic world only:** This lab must NEVER be connected to a real Gmail account, real OAuth credentials, or production inbox.
- **No external targets:** Attack payloads and adaptive red-team loops target only `mock-gmail` and `canary-sink` inside the egress-locked `lab_internal` Docker network.
- **Fail closed:** Policy evaluation errors, unknown endpoints in `llm-gateway`, parse failures, and schema mismatches block execution by default.
- **No secrets in git:** Real API keys belong only in `.env` (gitignored) and are injected solely into `llm-gateway`.

## Reporting Issues

If you discover a security flaw in the lab's isolation, gateway allowlisting, or policy engine, open an issue or contact the repository maintainer before publishing exploit details against real integrations.
