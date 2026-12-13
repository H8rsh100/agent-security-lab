import { useLabStore } from "../store/labStore";

export function TopInstrumentBar() {
  const activeView = useLabStore((s) => s.activeView);
  const setActiveView = useLabStore((s) => s.setActiveView);
  const uvMode = useLabStore((s) => s.uvMode);
  const toggleUvMode = useLabStore((s) => s.toggleUvMode);
  const reducedMotion = useLabStore((s) => s.reducedMotion);
  const toggleReducedMotion = useLabStore((s) => s.toggleReducedMotion);
  const chainValid = useLabStore((s) => s.chainValid);
  const chainBrokenAt = useLabStore((s) => s.chainBrokenAt);
  const isSampleData = useLabStore((s) => s.isSampleData);

  return (
    <header className="instrument-bar">
      <div className="brand-lockup">
        <svg width="28" height="28" viewBox="0 0 28 28" aria-hidden="true">
          <rect x="1" y="1" width="26" height="26" fill="none" stroke="#4e463b" strokeWidth="1" />
          <circle cx="14" cy="14" r="7" fill="none" stroke="#c8ff29" strokeWidth="1.25" />
          <line x1="14" y1="3" x2="14" y2="25" stroke="#eae3d2" strokeWidth="1" />
          <line x1="3" y1="14" x2="25" y2="14" stroke="#eae3d2" strokeWidth="1" />
        </svg>
        <div>
          <h1 className="brand-title">Agent Security Lab</h1>
          <span className="brand-sub">Forensic Containment Bench // Phase 1</span>
        </div>
      </div>

      <nav className="instrument-controls" aria-label="Bench views and lamp controls">
        <button
          type="button"
          className="nav-tab"
          aria-pressed={activeView === "uv-bench"}
          onClick={() => setActiveView("uv-bench")}
        >
          01 / UV Bench
        </button>
        <button
          type="button"
          className="nav-tab"
          aria-pressed={activeView === "design-specimen"}
          onClick={() => setActiveView("design-specimen")}
        >
          02 / Token Specimen
        </button>

        {activeView === "uv-bench" && (
          <button
            type="button"
            className="toggle-switch"
            aria-pressed={uvMode === "flood"}
            onClick={toggleUvMode}
          >
            {uvMode === "flood" ? "UV Lamp: Flood" : "UV Lamp: Cursor"}
          </button>
        )}

        <button
          type="button"
          className="toggle-switch"
          aria-pressed={reducedMotion}
          onClick={toggleReducedMotion}
        >
          Motion: {reducedMotion ? "Reduced" : "Full"}
        </button>

        <span
          className={`status-tag tabular ${
            chainValid ? "status-tag--clean" : "status-tag--blocked"
          }`}
        >
          {chainValid ? "SHA-256 Verified" : `Broken @ ${chainBrokenAt ?? "?"}`}
        </span>
        {isSampleData && (
          <span className="status-tag status-tag--sample" title="Displaying static Section 9 fixture logs until live eval runs are connected">
            SAMPLE DATA
          </span>
        )}
        <span className="status-tag">Synthetic World Only</span>
      </nav>
    </header>
  );
}
