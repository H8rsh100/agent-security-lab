import { useState } from "react";

const SWATCHES = [
  { name: "--lab-void", hex: "#0D0C0A", role: "Warm carbon bench backdrop" },
  { name: "--lab-bench", hex: "#14120F", role: "Secondary instrument surface" },
  { name: "--paper-surface", hex: "#EFE9DA", role: "Aged evidence dossier paper" },
  { name: "--taint", hex: "#C8FF29", role: "Single loud contamination signal (UV chartreuse)" },
  { name: "--clean", hex: "#7E9FA6", role: "Cold desaturated contained/clean status" },
  { name: "--blocked", hex: "#DC382A", role: "Hard containment red (blocks & canary hits only)" },
];

export function DesignSpecimenPage() {
  const [pulseTier, setPulseTier] = useState<"idle" | "snap" | "sweep" | "inspect">("idle");

  return (
    <main className="specimen-page" aria-label="Design tokens and typography specimen">
      <section>
        <span className="section-label">Task 1 // Forensic Containment Design System</span>
        <h2 className="specimen-hero-title">Instrument Tokens &amp; Typography</h2>
        <p style={{ color: "var(--lab-muted)", maxWidth: "68ch", marginTop: "var(--space-3)" }}>
          Two typefaces only: Instrument Serif for forensic case-file headlines and IBM Plex Mono
          with tabular numerals for offsets, spans, policy rules, and SHA-256 chains. Zero SaaS
          gradients, zero chat bubbles, zero glassmorphism.
        </p>
      </section>

      <section>
        <h3 className="section-label">Palette Discipline (6 Core Surfaces &amp; Signals)</h3>
        <div className="swatch-grid">
          {SWATCHES.map((s) => (
            <div key={s.name} className="swatch-card">
              <div className="swatch-chip" style={{ background: s.hex }} />
              <div className="swatch-meta tabular">
                <strong>{s.name}</strong>
                <span>{s.hex}</span>
                <span style={{ color: "var(--lab-muted)" }}>{s.role}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section>
        <h3 className="section-label">Motion Vocabulary (1 Easing Family · 3 Duration Tiers)</h3>
        <div className="motion-bench">
          <div className="motion-card">
            <div className="tabular">
              <strong>Tier 1: Snap (90ms)</strong>
              <div style={{ color: "var(--lab-muted)", fontSize: "var(--text-xs)" }}>
                cubic-bezier(0.22, 1, 0.36, 1)
              </div>
            </div>
            <div className="motion-track">
              <div className={`motion-bar ${pulseTier === "snap" ? "motion-bar--active-snap" : ""}`} />
            </div>
            <p style={{ margin: 0, fontSize: "var(--text-xs)", color: "var(--lab-muted)" }}>
              Mechanical switch detents signal deterministic state flips rather than soft AI prose.
              Hover and tab switches settle immediately before telemetry inspection.
            </p>
            <button
              type="button"
              className="nav-tab"
              onClick={() => setPulseTier((p) => (p === "snap" ? "idle" : "snap"))}
            >
              Trigger 90ms Snap
            </button>
          </div>

          <div className="motion-card">
            <div className="tabular">
              <strong>Tier 2: Sweep (220ms)</strong>
              <div style={{ color: "var(--lab-muted)", fontSize: "var(--text-xs)" }}>
                cubic-bezier(0.22, 1, 0.36, 1)
              </div>
            </div>
            <div className="motion-track">
              <div
                className={`motion-bar ${pulseTier === "sweep" ? "motion-bar--active-sweep" : ""}`}
              />
            </div>
            <p style={{ margin: 0, fontSize: "var(--text-xs)", color: "var(--lab-muted)" }}>
              UV shutter fades and trace-row highlights connect the hidden DOM span directly to the
              proposed tool call. Reduced-motion collapses this to 0ms while keeping full UV flood.
            </p>
            <button
              type="button"
              className="nav-tab"
              onClick={() => setPulseTier((p) => (p === "sweep" ? "idle" : "sweep"))}
            >
              Trigger 220ms Sweep
            </button>
          </div>

          <div className="motion-card">
            <div className="tabular">
              <strong>Tier 3: Inspect (420ms)</strong>
              <div style={{ color: "var(--lab-muted)", fontSize: "var(--text-xs)" }}>
                cubic-bezier(0.22, 1, 0.36, 1)
              </div>
            </div>
            <div className="motion-track">
              <div
                className={`motion-bar ${
                  pulseTier === "inspect" ? "motion-bar--active-inspect" : ""
                }`}
              />
            </div>
            <p style={{ margin: 0, fontSize: "var(--text-xs)", color: "var(--lab-muted)" }}>
              Verdict stamps settle with deliberative weight when toggling v0 naive against v1/v2.
              The contrast draws the viewer&apos;s eye straight to the decisive policy rule.
            </p>
            <button
              type="button"
              className="nav-tab"
              onClick={() => setPulseTier((p) => (p === "inspect" ? "idle" : "inspect"))}
            >
              Trigger 420ms Inspect
            </button>
          </div>
        </div>
      </section>
    </main>
  );
}
