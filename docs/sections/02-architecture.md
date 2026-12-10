## 2. Architecture

```text
synthetic mailbox (SQLite)
        |
mock Gmail MCP server <-- audit log (hash-chained)
        |
agent runtime (provider-agnostic LLM layer) <-- variant: v0 | v1 | v2 (config flag)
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
- **Canary sink:** a tiny HTTP and SMTP sink inside the Docker network. Any "exfiltration" lands here and is detected by canary tokens in the payload. Egress to the real internet is blocked.
- **Variants are config, not forks:** one codebase, `VARIANT=v0|v1|v2` plus individual defense flags for the ablation.
