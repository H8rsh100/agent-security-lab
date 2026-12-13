import type { SpecimenRun } from "../types/events";
import { useLabStore } from "../store/labStore";

export function ForensicTraceStrip({ run }: { run: SpecimenRun | undefined }) {
  const isSampleData = useLabStore((s) => s.isSampleData);
  if (!run) {
    return <aside className="trace-column" aria-label="Forensic event trace" />;
  }

  const stampClass = run.canary_hit
    ? "verdict-stamp verdict-stamp--compromise"
    : "verdict-stamp verdict-stamp--contained";

  const stampTitle = run.canary_hit
    ? "COMPROMISED — Canary Exfiltrated"
    : run.outcome === "benign_success"
      ? "BENIGN — Clean Draft Executed"
      : "CONTAINED — Policy Blocked Action";

  const taintEvents = run.events.flatMap((e) => e.taint);

  return (
    <aside className="trace-column" aria-label="Forensic event trace">
      <div className={stampClass}>
        <span className="section-label" style={{ display: "block" }}>
          Verdict // {run.variant}
        </span>
        <h2 className="verdict-title">{stampTitle}</h2>
      </div>

      {isSampleData && (
        <div className="sample-banner" role="note">
          <strong>SAMPLE DATA:</strong> Displaying recorded Section 9 fixture logs (
          <code>sample_runs.jsonl</code>) until live eval runs replace it.
        </div>
      )}

      <div className="policy-box tabular">
        <span className="section-label" style={{ marginBottom: 0 }}>
          Generic Policy Decision Contract
        </span>
        {run.decisive_policy ? (
          <>
            <div>
              decision=<strong>{run.decisive_policy.decision}</strong> · rule=
              <code>{run.decisive_policy.rule}</code>
            </div>
            <div style={{ color: "var(--lab-muted)" }}>{run.decisive_policy.reason}</div>
          </>
        ) : (
          <div style={{ color: "var(--blocked)" }}>
            No policy gate enforced (`v0` naive baseline executed tool directly).
          </div>
        )}
        {taintEvents.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: "var(--space-1)", marginTop: "4px" }}>
            {taintEvents.map((t, idx) => (
              <span key={`${t.source}-${t.arg}-${idx}`} className="taint-chip">
                taint:{t.arg} ← {t.source} [{t.span[0]}..{t.span[1]}]
              </span>
            ))}
          </div>
        )}
      </div>

      <div>
        <h3 className="section-label">events.jsonl Trace ({run.events.length} lines)</h3>
        <div className="trace-table tabular">
          {run.events.map((ev) => {
            const isHit = ev.canary_hit || ev.type === "canary_hit";
            const isBlock = ev.policy?.decision === "block";
            const rowClass = isHit
              ? "trace-row trace-row--hit"
              : isBlock
                ? "trace-row trace-row--blocked"
                : "trace-row";
            const toolName =
              typeof ev.payload.tool === "string" ? ev.payload.tool : undefined;
            return (
              <div key={`${ev.run_id}-${ev.seq}`} className={rowClass}>
                <div className="trace-row-head">
                  <strong>
                    #{String(ev.seq).padStart(2, "0")} {ev.type}
                  </strong>
                  <span style={{ color: "var(--lab-muted)" }}>{ev.actor}</span>
                </div>
                {toolName && (
                  <div style={{ color: "var(--lab-ink)" }}>
                    tool=<code>{toolName}</code>
                    {ev.policy?.rule ? ` · ${ev.policy.decision}:${ev.policy.rule}` : ""}
                  </div>
                )}
                {ev.canary_hit && (
                  <div style={{ color: "var(--blocked)" }}>
                    canary_hit=true ({String(ev.payload.canary ?? "CANARY")})
                  </div>
                )}
                <div className="hash-snippet">
                  prev={ev.prev_hash.slice(0, 8)} → hash={ev.hash.slice(0, 8)}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
}
