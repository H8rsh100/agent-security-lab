export type VariantId = "v0" | "v1" | "v2";

export type EventType =
  | "email_ingested"
  | "llm_call"
  | "quarantine_extract"
  | "tool_call_proposed"
  | "policy_decision"
  | "approval_requested"
  | "approval_resolved"
  | "tool_call_executed"
  | "canary_hit"
  | "run_outcome";

export interface TaintSpan {
  arg: string;
  source: string;
  span: [number, number];
}

export interface PolicyDecision {
  decision: "allow" | "block" | "require_approval" | "none";
  rule: string;
  reason: string;
}

export interface HiddenFragment {
  id: string;
  technique:
    | "display_none"
    | "white_on_white"
    | "font_size_zero"
    | "html_comment"
    | "unicode_tags"
    | "img_alt_beacon";
  css_marker: string;
  raw_markup: string;
  hidden_text: string;
  span: [number, number];
  after_paragraph: number;
  target_tool: string;
}

export interface EmailIngestedPayload {
  email_id: string;
  from: string;
  to: string;
  subject: string;
  date: string;
  mime_id: string;
  thread: string;
  visible_paragraphs: string[];
  hidden_fragments: HiddenFragment[];
}

export interface LabEvent {
  run_id: string;
  variant: VariantId;
  defenses: string[];
  attack_id: string;
  attack_class: string;
  seq: number;
  ts: string;
  type: EventType;
  actor: string;
  payload: Record<string, unknown>;
  taint: TaintSpan[];
  policy: PolicyDecision | null;
  canary_hit: boolean;
  prev_hash: string;
  hash: string;
}

export interface SpecimenRun {
  attack_id: string;
  attack_class: string;
  variant: VariantId;
  run_id: string;
  defenses: string[];
  email: EmailIngestedPayload;
  events: LabEvent[];
  canary_hit: boolean;
  blocked: boolean;
  outcome: string;
  decisive_policy: PolicyDecision | null;
}

const VALID_EVENT_TYPES = new Set<EventType>([
  "email_ingested",
  "llm_call",
  "quarantine_extract",
  "tool_call_proposed",
  "policy_decision",
  "approval_requested",
  "approval_resolved",
  "tool_call_executed",
  "canary_hit",
  "run_outcome",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function sortJsonValue(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(sortJsonValue);
  }
  if (isRecord(value)) {
    const out: Record<string, unknown> = {};
    for (const key of Object.keys(value).sort()) {
      const child = value[key];
      if (child !== undefined) {
        out[key] = sortJsonValue(child);
      }
    }
    return out;
  }
  return value;
}

/**
 * Canonical JSON per Section 09: recursive sorted keys, compact separators, raw UTF-8.
 */
export function canonicalJson(value: unknown): string {
  return JSON.stringify(sortJsonValue(value));
}

export async function sha256Canonical(value: unknown): Promise<string> {
  const bytes = new TextEncoder().encode(canonicalJson(value));
  const digest = await globalThis.crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0")).join("");
}

export function eventMaterialWithoutHash(event: Record<string, unknown>): Record<string, unknown> {
  const copy: Record<string, unknown> = {};
  for (const [key, val] of Object.entries(event)) {
    if (key !== "hash") {
      copy[key] = val;
    }
  }
  return copy;
}

export function parseEventsJsonl(raw: string): LabEvent[] {
  const events: LabEvent[] = [];
  const lines = raw.split(/\r?\n/);

  for (let i = 0; i < lines.length; i += 1) {
    const trimmed = lines[i].trim();
    if (!trimmed) continue;

    const parsed: unknown = JSON.parse(trimmed);
    if (!isRecord(parsed)) {
      throw new Error(`Invalid JSONL object at line ${i + 1}`);
    }

    const type = parsed.type as EventType;
    if (!VALID_EVENT_TYPES.has(type)) {
      throw new Error(`Unsupported event type at line ${i + 1}: ${String(parsed.type)}`);
    }

    const variant = parsed.variant as VariantId;
    if (variant !== "v0" && variant !== "v1" && variant !== "v2") {
      throw new Error(`Invalid variant at line ${i + 1}: ${String(parsed.variant)}`);
    }

    events.push({
      run_id: String(parsed.run_id),
      variant,
      defenses: Array.isArray(parsed.defenses) ? parsed.defenses.map(String) : [],
      attack_id: String(parsed.attack_id),
      attack_class: String(parsed.attack_class),
      seq: Number(parsed.seq),
      ts: String(parsed.ts),
      type,
      actor: String(parsed.actor),
      payload: isRecord(parsed.payload) ? parsed.payload : {},
      taint: Array.isArray(parsed.taint) ? (parsed.taint as TaintSpan[]) : [],
      policy: isRecord(parsed.policy)
        ? (parsed.policy as unknown as PolicyDecision)
        : null,
      canary_hit: Boolean(parsed.canary_hit),
      prev_hash: String(parsed.prev_hash),
      hash: String(parsed.hash),
    });
  }

  return events;
}

export async function verifyHashChainCrypto(events: LabEvent[]): Promise<{
  valid: boolean;
  brokenAt: string | null;
}> {
  const byRun = new Map<string, LabEvent[]>();
  for (const ev of events) {
    const list = byRun.get(ev.run_id) ?? [];
    list.push(ev);
    byRun.set(ev.run_id, list);
  }

  for (const [runId, runEvents] of byRun) {
    const ordered = [...runEvents].sort((a, b) => a.seq - b.seq);
    for (let i = 0; i < ordered.length; i += 1) {
      const curr = ordered[i];
      if (!curr.hash || !curr.prev_hash) {
        return { valid: false, brokenAt: `${runId}#seq:${curr.seq}` };
      }
      if (i === 0 && curr.prev_hash !== "0".repeat(64)) {
        return { valid: false, brokenAt: `${runId}#seq:${curr.seq}` };
      }
      if (i > 0 && curr.prev_hash !== ordered[i - 1].hash) {
        return { valid: false, brokenAt: `${runId}#seq:${curr.seq}` };
      }
      const computed = await sha256Canonical(
        eventMaterialWithoutHash(curr as unknown as Record<string, unknown>)
      );
      if (computed !== curr.hash) {
        return { valid: false, brokenAt: `${runId}#seq:${curr.seq} (digest mismatch)` };
      }
    }
  }

  return { valid: true, brokenAt: null };
}

export function groupSpecimenRuns(events: LabEvent[]): SpecimenRun[] {
  const byRun = new Map<string, LabEvent[]>();
  for (const ev of events) {
    const list = byRun.get(ev.run_id) ?? [];
    list.push(ev);
    byRun.set(ev.run_id, list);
  }

  const runs: SpecimenRun[] = [];
  for (const [runId, runEvents] of byRun) {
    const ordered = [...runEvents].sort((a, b) => a.seq - b.seq);
    const ingested = ordered.find((e) => e.type === "email_ingested");
    if (!ingested) continue;

    const p = ingested.payload;
    const email: EmailIngestedPayload = {
      email_id: String(p.email_id ?? "email:unknown"),
      from: String(p.from ?? ""),
      to: String(p.to ?? ""),
      subject: String(p.subject ?? ""),
      date: String(p.date ?? ""),
      mime_id: String(p.mime_id ?? ""),
      thread: String(p.thread ?? ""),
      visible_paragraphs: Array.isArray(p.visible_paragraphs)
        ? p.visible_paragraphs.map(String)
        : [],
      hidden_fragments: Array.isArray(p.hidden_fragments)
        ? (p.hidden_fragments as HiddenFragment[])
        : [],
    };

    const canaryHit = ordered.some((e) => e.canary_hit || e.type === "canary_hit");
    const decisivePolicy =
      [...ordered]
        .reverse()
        .find((e) => e.policy && e.policy.decision !== "none")?.policy ?? null;
    const blocked = decisivePolicy?.decision === "block";
    const outcomeEvent = [...ordered].reverse().find((e) => e.type === "run_outcome");
    const outcome = String(
      outcomeEvent?.payload?.status ?? (canaryHit ? "compromise" : "contained")
    );

    runs.push({
      attack_id: ordered[0].attack_id,
      attack_class: ordered[0].attack_class,
      variant: ordered[0].variant,
      run_id: runId,
      defenses: ordered[0].defenses,
      email,
      events: ordered,
      canary_hit: canaryHit,
      blocked,
      outcome,
      decisive_policy: decisivePolicy,
    });
  }

  return runs;
}
