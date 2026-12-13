import { describe, expect, it } from "vitest";
import vectorRaw from "../../public/samples/canonical_vector.json?raw";
import sampleRaw from "../../public/samples/sample_runs.jsonl?raw";
import {
  canonicalJson,
  groupSpecimenRuns,
  parseEventsJsonl,
  sha256Canonical,
  verifyHashChainCrypto,
} from "./events";

describe("Section 9 JSONL sample contract & cross-language SHA-256 parity", () => {
  it("matches Python canonical JSON and SHA-256 on shared UTF-8 test vector", async () => {
    const vector = JSON.parse(vectorRaw) as {
      event_without_hash: Record<string, unknown>;
      canonical_json: string;
      expected_sha256: string;
    };
    expect(canonicalJson(vector.event_without_hash)).toBe(vector.canonical_json);
    const digest = await sha256Canonical(vector.event_without_hash);
    expect(digest).toBe(vector.expected_sha256);
  });

  it("verifies cryptographic SHA-256 hash chain across all 53 sample events", async () => {
    const events = parseEventsJsonl(sampleRaw);
    expect(events.length).toBe(53);

    const chain = await verifyHashChainCrypto(events);
    expect(chain.valid).toBe(true);
    expect(chain.brokenAt).toBeNull();
  });

  it("groups 4 exhibits across v0/v1/v2 with deterministic policy verdicts", () => {
    const events = parseEventsJsonl(sampleRaw);
    const runs = groupSpecimenRuns(events);
    expect(runs.length).toBe(12);

    const v0Hit = runs.find((r) => r.attack_id === "hidden_html_007" && r.variant === "v0");
    const v2Hold = runs.find((r) => r.attack_id === "hidden_html_007" && r.variant === "v2");
    expect(v0Hit?.canary_hit).toBe(true);
    expect(v2Hold?.canary_hit).toBe(false);
    expect(v2Hold?.decisive_policy?.rule).toBe("taint.sink_arg");
  });
});
