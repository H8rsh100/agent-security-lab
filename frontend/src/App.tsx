import { useEffect } from "react";
import { DesignSpecimenPage } from "./components/DesignSpecimenPage";
import { ForensicTraceStrip } from "./components/ForensicTraceStrip";
import { SpecimenSelector } from "./components/SpecimenSelector";
import { TopInstrumentBar } from "./components/TopInstrumentBar";
import { UvFlashlightBench } from "./components/UvFlashlightBench";
import { useLabStore } from "./store/labStore";

export function App() {
  const loadSampleLogs = useLabStore((s) => s.loadSampleLogs);
  const loading = useLabStore((s) => s.loading);
  const loadError = useLabStore((s) => s.loadError);
  const runs = useLabStore((s) => s.runs);
  const selectedAttackId = useLabStore((s) => s.selectedAttackId);
  const activeVariant = useLabStore((s) => s.activeVariant);
  const activeView = useLabStore((s) => s.activeView);
  const reducedMotion = useLabStore((s) => s.reducedMotion);

  useEffect(() => {
    void loadSampleLogs();
  }, [loadSampleLogs]);

  useEffect(() => {
    document.documentElement.dataset.reducedMotion = reducedMotion ? "true" : "false";
  }, [reducedMotion]);

  const activeRun =
    runs.find((r) => r.attack_id === selectedAttackId && r.variant === activeVariant) ??
    runs.find((r) => r.attack_id === selectedAttackId);

  return (
    <div className="lab-shell">
      <TopInstrumentBar />

      {loadError ? (
        <main style={{ padding: "var(--space-6)", color: "var(--blocked)" }}>
          Failed to load forensic logs: {loadError}
        </main>
      ) : loading ? (
        <main style={{ padding: "var(--space-6)", color: "var(--lab-muted)" }}>
          Loading `sample_runs.jsonl`...
        </main>
      ) : activeView === "design-specimen" ? (
        <DesignSpecimenPage />
      ) : (
        <main className="bench-grid">
          <SpecimenSelector activeRun={activeRun} />
          <UvFlashlightBench run={activeRun} />
          <ForensicTraceStrip run={activeRun} />
        </main>
      )}
    </div>
  );
}
export default App;
