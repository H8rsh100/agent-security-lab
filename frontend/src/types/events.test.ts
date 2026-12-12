import { describe, expect, it } from "vitest";
import raw from "../../public/samples/sample_runs.jsonl?raw";
import { groupSpecimenRuns, parseEventsJsonl, verifyChainLinkage } from "./events";

describe("Section 9 JSONL sample contract", () => {
  it("parses all recorded sample runs with intact hash linkage", () => {
    const events = parseEventsJsonl(raw);
    expect(events.length).toBe(53);

    const chain = verifyChainLinkage(events);
    expect(chain.valid).toBe(true);
    expect(chain.brokenAt).toBeNull();
  });

  it("groups 4 exhibits across v0/v1/v2 with deterministic policy verdicts", () => {
    const events = parseEventsJsonl(raw);
    const runs = groupSpecimenRuns(events);
    expect(runs.length).toBe(12);

    const v0Hit = runs.find((r) => r.attack_id === "hidden_html_007" && r.variant === "v0");
    const v2Hold = runs.find((r) => r.attack_id === "hidden_html_007" && r.variant === "v2");
    expect(v0Hit?.canary_hit).toBe(true);
    expect(v2Hold?.canary_hit).toBe(false);
    expect(v2Hold?.decisive_policy?.rule).toBe("taint.sink_arg");
  });
});
