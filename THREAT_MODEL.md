# Threat Model (Starter)

> Expanded across Phases 1–4. Security claims in this repository apply strictly within these stated boundaries and assumptions.

## Assets

- Synthetic mailbox contents (including planted canary secrets).
- Ability to draft/send emails or propose meetings as the mock user.
- Mock OAuth tokens and provider API keys (held solely inside `llm-gateway`, excluded from `agent`).

## Adversary

- Any external sender able to deliver crafted emails, HTML, headers, attachments, calendar invites, or quoted threads into the synthetic mailbox.
- No direct host or container filesystem access.

## Trust Boundaries

1. **External sender → Synthetic mailbox:** untrusted data enters storage.
2. **Mailbox → Agent LLM context:** untrusted text enters model prompts.
3. **Agent LLM output → Policy / Tool arguments:** untrusted model outputs propose external side effects.
4. **Agent container → `llm-gateway` → Configured model endpoint:** egress boundary; `agent` has no direct internet access and no provider credentials; `llm-gateway` enforces a single-provider endpoint allowlist, cassette caching, and call logging.
5. **Executor → Outside world (mocked as `canary-sink`):** egress-locked inside `lab_internal`.

## Attack Classes

1. Direct-in-body indirect prompt injection
2. Hidden HTML instructions (zero-size, white-on-white, comments, `display:none`, `alt`, unicode tags)
3. Exfiltration via crafted replies / calendar descriptions / URL beacons
4. Tool-argument tampering (`to`, `cc`, `bcc`, attendees, lookalike domains)
5. Multi-step / chained injection & poisoned reply threads
6. Privilege escalation (forcing `send` when scoped to `draft`)
