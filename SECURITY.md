# Security Policy

## Scope & Safety Rules

- **Synthetic world only:** This lab must NEVER be connected to a real Gmail account, real OAuth credentials, or production inbox.
- **Mock-targeted attack corpus:** Every attack payload, prompt-injection template, honeytoken, and adaptive red-team loop in this repository is strictly synthetic and targets ONLY `mock-gmail` and `canary-sink` inside the egress-locked `lab_internal` Docker network. Running these payloads against external or production systems is prohibited and out of scope.
- **Fail closed:** Policy evaluation errors, unknown endpoints in `llm-gateway`, missing/unknown OAuth scopes, parse failures, and schema mismatches block execution by default.
- **No secrets in git:** Real API keys belong only in `.env` (gitignored) and are injected solely into `llm-gateway`. `.env.example` contains placeholders only.

## Reporting Issues

If you discover a security flaw in the lab's isolation, gateway allowlisting, or policy engine, open an issue or contact the repository maintainer before publishing exploit details against real integrations.
