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

### Canonicalization & Hash-Chain Spec (Python ↔ TypeScript Parity)

Both the backend logger (Python) and browser verifier (TypeScript) MUST hash events identically:
1. Remove the `"hash"` key from the event object (`"prev_hash"` stays included; `"seq": 1` uses `"0" * 64`).
2. Recursively sort all object keys lexicographically (code-point order; preserve array element order; omit `undefined` keys).
3. Serialize JSON with **zero extra whitespace** (`separators=(",", ":")` in Python; `JSON.stringify` with no spacing argument in JS/TS) and **raw UTF-8** (`ensure_ascii=False` in Python; do not escape non-ASCII characters like `—` or `€`).
4. Compute lowercase 64-hex `SHA-256` over the UTF-8 bytes of that string.
5. Shared cross-language test vector: `backend/runs/samples/canonical_vector.json` (expected SHA-256: `1204176b07a1245ffbb763dbd4c83a600a2380ab60dc0dc3f66c145aa25795b9`).

Freeze this schema early; both tracks depend on it. Changes go through a `version` field.
