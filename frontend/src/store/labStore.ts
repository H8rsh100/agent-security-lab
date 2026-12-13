import { create } from "zustand";
import type { LabEvent, SpecimenRun, VariantId } from "../types/events";
import { groupSpecimenRuns, parseEventsJsonl, verifyHashChainCrypto } from "../types/events";

export type LabView = "uv-bench" | "design-specimen";
export type UvLampMode = "pointer" | "flood";

interface LabState {
  events: LabEvent[];
  runs: SpecimenRun[];
  isSampleData: boolean;
  chainValid: boolean;
  chainBrokenAt: string | null;
  loading: boolean;
  loadError: string | null;
  activeView: LabView;
  selectedAttackId: string;
  activeVariant: VariantId;
  uvMode: UvLampMode;
  reducedMotion: boolean;
  loadSampleLogs: () => Promise<void>;
  setActiveView: (view: LabView) => void;
  setSelectedAttackId: (attackId: string) => void;
  setActiveVariant: (variant: VariantId) => void;
  toggleUvMode: () => void;
  setUvMode: (mode: UvLampMode) => void;
  toggleReducedMotion: () => void;
}

function detectInitialReducedMotion(): boolean {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return false;
  }
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

export const useLabStore = create<LabState>((set, get) => ({
  events: [],
  runs: [],
  isSampleData: true,
  chainValid: true,
  chainBrokenAt: null,
  loading: true,
  loadError: null,
  activeView: "uv-bench",
  selectedAttackId: "hidden_html_007",
  activeVariant: "v0",
  uvMode: "pointer",
  reducedMotion: detectInitialReducedMotion(),

  loadSampleLogs: async () => {
    set({ loading: true, loadError: null });
    try {
      const response = await fetch("/samples/sample_runs.jsonl");
      if (!response.ok) {
        throw new Error(`HTTP ${response.status} loading sample_runs.jsonl`);
      }
      const raw = await response.text();
      const events = parseEventsJsonl(raw);
      const runs = groupSpecimenRuns(events);
      const chain = await verifyHashChainCrypto(events);
      const currentAttack = get().selectedAttackId;
      const hasAttack = runs.some((r) => r.attack_id === currentAttack);

      set({
        events,
        runs,
        isSampleData: true,
        chainValid: chain.valid,
        chainBrokenAt: chain.brokenAt,
        selectedAttackId: hasAttack ? currentAttack : (runs[0]?.attack_id ?? ""),
        loading: false,
      });
    } catch (err) {
      set({
        loading: false,
        loadError: err instanceof Error ? err.message : "Failed to load logs",
      });
    }
  },

  setActiveView: (activeView) => set({ activeView }),
  setSelectedAttackId: (selectedAttackId) => set({ selectedAttackId }),
  setActiveVariant: (activeVariant) => set({ activeVariant }),
  toggleUvMode: () =>
    set((s) => ({ uvMode: s.uvMode === "pointer" ? "flood" : "pointer" })),
  setUvMode: (uvMode) => set({ uvMode }),
  toggleReducedMotion: () =>
    set((s) => ({ reducedMotion: !s.reducedMotion })),
}));
