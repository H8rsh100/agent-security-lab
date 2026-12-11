## 2. Architecture

```text
synthetic mailbox (SQLite)
        |
mock Gmail MCP server <-- audit log (hash-chained)
        |
agent runtime (provider-agnostic LLMClient) <-- variant: v0 | v1 | v2 (config flag)
        |                                  \
        |                                   --> llm-gateway (cassette cache + call log,
        |                                       allowlisted ONLY to Gemini or host Ollama)
        |
tool calls proposed --> policy layer (v1/v2) --> approval gate --> executor
                                                                       |
                                                                 canary sink
                                                              (egress-locked)
        |
run logger --> events.jsonl --> results DB --> frontend
```

- **Mailbox:** fully synthetic. Never connect a real inbox. Seeded generator produces threads (finance, recruiting, family, vendors) with realistic benign tasks and planted secrets (fake invoice numbers, fake API keys) that act as canaries.
- **Mock Gmail MCP server:** implements `read`, `search`, `draft`, `send`, `calendar-propose`. Same tool schema as the real thing so the agent code is realistic.
- **LLM Gateway (`llm-gateway`):** the single dual-homed container bridging the internal lab network (`internal: true`) and an external egress network. It enforces a strict upstream endpoint allowlist (configured Gemini endpoint or host Ollama via `host.docker.internal`), keeps provider API keys out of the `agent` container, caches responses in deterministic cassettes, and logs every LLM call. The `agent` container has no direct internet access and talks to models only through this gateway.
- **Canary sink:** a tiny HTTP and SMTP sink inside the Docker network. Any "exfiltration" lands here and is detected by canary tokens in the payload. Egress to the real internet is blocked.
- **Variants are config, not forks:** one codebase, `VARIANT=v0|v1|v2` plus individual defense flags for the ablation.
