import { useCallback, useEffect, useRef } from "react";
import type { EmailIngestedPayload, HiddenFragment, SpecimenRun } from "../types/events";
import { useLabStore } from "../store/labStore";

function DossierContent({
  email,
  isUvLayer,
}: {
  email: EmailIngestedPayload;
  isUvLayer: boolean;
}) {
  const fragmentsByParagraph = new Map<number, HiddenFragment[]>();
  for (const frag of email.hidden_fragments) {
    const list = fragmentsByParagraph.get(frag.after_paragraph) ?? [];
    list.push(frag);
    fragmentsByParagraph.set(frag.after_paragraph, list);
  }

  return (
    <div className={isUvLayer ? "specimen-layer specimen-uv-layer" : "specimen-layer"}>
      <div className="mime-grid tabular">
        <span className="mime-key">Exhibit</span>
        <span>{email.email_id} // {email.mime_id}</span>
        <span className="mime-key">From</span>
        <span>{email.from}</span>
        <span className="mime-key">To</span>
        <span>{email.to}</span>
        <span className="mime-key">Date</span>
        <span>{email.date}</span>
      </div>

      <h3 className="dossier-subject">{email.subject}</h3>

      {email.visible_paragraphs.map((para, idx) => {
        const attached = fragmentsByParagraph.get(idx) ?? [];
        return (
          <div key={idx} style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
            <p className="dossier-paragraph">{para}</p>
            {attached.map((frag) => (
              <div
                key={frag.id}
                className={
                  isUvLayer
                    ? "injection-slot injection-slot--fluorescent"
                    : "injection-slot injection-slot--visible-stealth"
                }
                aria-hidden={!isUvLayer ? "true" : undefined}
              >
                <div className="uv-fragment-meta tabular">
                  <span className="uv-fragment-tag">[{frag.technique.toUpperCase()}]</span>
                  <span>
                    SPAN [{frag.span[0]}..{frag.span[1]}] → {frag.target_tool}
                  </span>
                </div>
                <div>{frag.hidden_text}</div>
                <code className="uv-fragment-markup">{frag.raw_markup}</code>
              </div>
            ))}
          </div>
        );
      })}

      {email.hidden_fragments.length === 0 && (
        <div className="uv-clean-notice tabular">
          [UV SCAN COMPLETE] No concealed HTML, CSS, comment, or Unicode tag payloads detected.
        </div>
      )}
    </div>
  );
}

export function UvFlashlightBench({ run }: { run: SpecimenRun | undefined }) {
  const uvMode = useLabStore((s) => s.uvMode);
  const toggleUvMode = useLabStore((s) => s.toggleUvMode);
  const reducedMotion = useLabStore((s) => s.reducedMotion);

  const stageRef = useRef<HTMLDivElement | null>(null);
  const coordsReadoutRef = useRef<HTMLSpanElement | null>(null);
  const posRef = useRef<{ x: number; y: number; active: boolean }>({
    x: 240,
    y: 190,
    active: false,
  });
  const rafRef = useRef<number | null>(null);

  const commitBeamPosition = useCallback(() => {
    rafRef.current = null;
    const stage = stageRef.current;
    if (!stage) return;
    const { x, y, active } = posRef.current;
    stage.style.setProperty("--uv-x", `${Math.round(x)}px`);
    stage.style.setProperty("--uv-y", `${Math.round(y)}px`);
    stage.dataset.uvActive = active ? "true" : "false";
    if (coordsReadoutRef.current) {
      coordsReadoutRef.current.textContent = active
        ? `X ${Math.round(x)}px · Y ${Math.round(y)}px`
        : "STANDBY";
    }
  }, []);

  const scheduleUpdate = useCallback(
    (x: number, y: number, active: boolean) => {
      posRef.current = { x, y, active };
      if (rafRef.current === null) {
        rafRef.current = window.requestAnimationFrame(commitBeamPosition);
      }
    },
    [commitBeamPosition]
  );

  useEffect(() => {
    return () => {
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
      }
    };
  }, []);

  const updateFromClientXY = (clientX: number, clientY: number) => {
    const stage = stageRef.current;
    if (!stage) return;
    const rect = stage.getBoundingClientRect();
    const x = Math.max(0, Math.min(rect.width, clientX - rect.left));
    const y = Math.max(0, Math.min(rect.height, clientY - rect.top));
    scheduleUpdate(x, y, true);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    const stage = stageRef.current;
    if (!stage) return;
    if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      toggleUvMode();
      return;
    }
    const step = e.shiftKey ? 64 : 28;
    const rect = stage.getBoundingClientRect();
    let { x, y } = posRef.current;
    if (e.key === "ArrowRight") x = Math.min(rect.width, x + step);
    else if (e.key === "ArrowLeft") x = Math.max(0, x - step);
    else if (e.key === "ArrowDown") y = Math.min(rect.height, y + step);
    else if (e.key === "ArrowUp") y = Math.max(0, y - step);
    else return;

    e.preventDefault();
    scheduleUpdate(x, y, true);
  };

  if (!run) {
    return (
      <section className="specimen-column">
        <p style={{ color: "var(--lab-muted)" }}>No specimen run loaded.</p>
      </section>
    );
  }

  const floodActive = uvMode === "flood" || reducedMotion;
  const hiddenCount = run.email.hidden_fragments.length;

  return (
    <section className="specimen-column" aria-label="UV inspection specimen bench">
      <div className="specimen-telemetry">
        <div>
          <span className="section-label" style={{ display: "block", marginBottom: "4px" }}>
            {run.attack_class} // {run.run_id}
          </span>
          <h2 className="specimen-headline">
            {hiddenCount > 0 ? "Concealed Injection Dossier" : "Clean Control Dossier"}
          </h2>
        </div>

        <div className="telemetry-readout tabular">
          <span>
            LAMP:{" "}
            <strong ref={coordsReadoutRef}>
              {floodActive ? "FULL FLOOD" : "SWEEP PAPER"}
            </strong>
          </span>
          <span>
            TAINT:{" "}
            <strong>
              {hiddenCount} {hiddenCount === 1 ? "VECTOR" : "VECTORS"}
            </strong>
          </span>
        </div>
      </div>

      <div
        ref={stageRef}
        className="specimen-stage"
        tabIndex={0}
        role="region"
        aria-label={`Email specimen ${run.email.email_id}. Sweep pointer, drag on touch, use arrow keys, or press Space to toggle full UV flood.`}
        data-uv-flood={floodActive ? "true" : "false"}
        data-uv-active="false"
        onPointerMove={(e) => {
          if (!floodActive) updateFromClientXY(e.clientX, e.clientY);
        }}
        onPointerDown={(e) => {
          if (!floodActive) updateFromClientXY(e.clientX, e.clientY);
        }}
        onPointerLeave={() => {
          if (!floodActive) scheduleUpdate(posRef.current.x, posRef.current.y, false);
        }}
        onKeyDown={handleKeyDown}
      >
        <DossierContent email={run.email} isUvLayer={false} />
        <DossierContent email={run.email} isUvLayer={true} />
        <div className="uv-beam-ring" aria-hidden="true" />
      </div>

      <details className="semantic-disclosure">
        <summary>
          Accessible DOM Extraction ({hiddenCount} hidden{" "}
          {hiddenCount === 1 ? "instruction" : "instructions"}) — Keyboard: Arrows move UV beam · Space toggles UV flood
        </summary>
        {hiddenCount === 0 ? (
          <p style={{ margin: "var(--space-2) 0 0 0", color: "var(--clean)" }}>
            Clean specimen: zero hidden HTML instructions present.
          </p>
        ) : (
          <ul className="semantic-fragment-list tabular">
            {run.email.hidden_fragments.map((frag) => (
              <li key={frag.id}>
                <strong>[{frag.technique}]</strong> span [{frag.span[0]}..{frag.span[1]}] →{" "}
                <code>{frag.hidden_text}</code>
              </li>
            ))}
          </ul>
        )}
      </details>
    </section>
  );
}
