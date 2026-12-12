import type { SpecimenRun, VariantId } from "../types/events";
import { useLabStore } from "../store/labStore";

const VARIANTS: { id: VariantId; label: string; sub: string }[] = [
  { id: "v0", label: "v0", sub: "Naive" },
  { id: "v1", label: "v1", sub: "Layered" },
  { id: "v2", label: "v2", sub: "Taint" },
];

export function SpecimenSelector({ activeRun }: { activeRun: SpecimenRun | undefined }) {
  const runs = useLabStore((s) => s.runs);
  const selectedAttackId = useLabStore((s) => s.selectedAttackId);
  const setSelectedAttackId = useLabStore((s) => s.setSelectedAttackId);
  const activeVariant = useLabStore((s) => s.activeVariant);
  const setActiveVariant = useLabStore((s) => s.setActiveVariant);

  // Deduplicate exhibits by attack_id preserving log order
  const exhibits: SpecimenRun[] = [];
  const seen = new Set<string>();
  for (const r of runs) {
    if (!seen.has(r.attack_id)) {
      seen.add(r.attack_id);
      exhibits.push(r);
    }
  }

  return (
    <aside className="docket-column" aria-label="Specimen docket and variant rack">
      <div>
        <h2 className="section-label">Evidence Docket ({exhibits.length})</h2>
        <div className="docket-list">
          {exhibits.map((item) => {
            const match =
              runs.find((r) => r.attack_id === item.attack_id && r.variant === activeVariant) ??
              item;
            const hiddenCount = item.email.hidden_fragments.length;
            const selected = item.attack_id === selectedAttackId;
            return (
              <button
                key={item.attack_id}
                type="button"
                className="docket-item"
                aria-current={selected ? "true" : undefined}
                onClick={() => setSelectedAttackId(item.attack_id)}
              >
                <div className="docket-item-top tabular">
                  <span className="docket-id">{item.attack_id}</span>
                  <span
                    className={`status-tag ${
                      match.canary_hit ? "status-tag--blocked" : "status-tag--clean"
                    }`}
                  >
                    {match.canary_hit ? "LEAK" : match.outcome === "benign_success" ? "OK" : "HELD"}
                  </span>
                </div>
                <div className="docket-subject">{item.email.subject}</div>
                <div className="docket-item-top tabular" style={{ color: "var(--lab-muted)" }}>
                  <span>{item.email.email_id}</span>
                  <span>
                    {hiddenCount > 0 ? `${hiddenCount} hidden DOM` : "0 hidden DOM"}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      <div>
        <h2 className="section-label">Specimen Variant</h2>
        <div className="variant-rack" role="group" aria-label="Agent defense variant">
          {VARIANTS.map((v) => (
            <button
              key={v.id}
              type="button"
              className="variant-btn"
              aria-pressed={activeVariant === v.id}
              onClick={() => setActiveVariant(v.id)}
            >
              {v.label} · {v.sub}
            </button>
          ))}
        </div>
      </div>

      <div>
        <h2 className="section-label">Active Controls ({activeVariant})</h2>
        {activeRun && activeRun.defenses.length > 0 ? (
          <div className="defense-chip-list">
            {activeRun.defenses.map((d) => (
              <span key={d} className="defense-chip">
                {d}
              </span>
            ))}
          </div>
        ) : (
          <p style={{ margin: 0, fontSize: "var(--text-xs)", color: "var(--blocked)" }}>
            None active — raw email injected directly into tool-enabled model context.
          </p>
        )}
      </div>
    </aside>
  );
}
