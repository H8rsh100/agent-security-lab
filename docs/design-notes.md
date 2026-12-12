# Design Notes — Forensic Containment Lab

Design system documentation for the **Agent Security Lab** frontend (`docs/sections/08-frontend-creative-direction-the-part-that-should.md` and `docs/sections/09-the-log-contract-what-connects-backend-to-fronte.md`).

## 1. Visual World & Anti-Patterns

- **World:** A forensic containment bench. Emails are physical paper evidence dossiers; the agent is a contained specimen (`v0`, `v1`, `v2`); untrusted payloads are fluorescent chemical contamination revealed under UV light.
- **Explicit bans:** No purple-blue SaaS gradients, no frosted glassmorphism cards, no chat bubbles, no rounded pill badges everywhere, no Inter-on-white dashboards, no stock icon libraries.

## 2. Color Tokens (`frontend/src/styles/tokens.css`)

| Token | Hex / Value | Role |
| :--- | :--- | :--- |
| `--lab-void` | `#0D0C0A` | Primary bench backdrop (warm carbon near-black) |
| `--lab-bench` | `#14120F` | Instrument surface & secondary panel |
| `--lab-panel` | `#1C1915` | Control bezels & specimen rails |
| `--lab-rule` | `#332E27` | 1px etched hairline borders |
| `--lab-ink` | `#EAE3D2` | High-contrast primary text on dark bench (~14.2:1 on `--lab-bench`) |
| `--lab-muted` | `#9E9585` | Secondary telemetry labels (~5.8:1 on `--lab-bench`) |
| `--paper-surface` | `#EFE9DA` | Aged-paper dossier surface for email specimens |
| `--paper-edge` | `#D5CBB3` | Dossier fold/border rule |
| `--paper-ink` | `#191714` | Primary dark ink on aged paper (~14.8:1 on `--paper-surface`) |
| `--paper-muted` | `#595246` | Specimen metadata captions on paper (~6.5:1 on `--paper-surface`) |
| `--taint` | `#C8FF29` | **Single contamination accent** (acid chartreuse UV fluorescence) |
| `--taint-ink` | `#121704` | High-contrast ink over `--taint` chips |
| `--clean` | `#7E9FA6` | Cold desaturated slate for clean/contained status |
| `--blocked` | `#DC382A` | Hard containment red used sparingly for block stamps & canary hits |
| `--uv-field` | `#161224` | Dark UV lamp absorption cone over specimen paper |

## 3. Typography (Two Families Only)

- **Display (`--font-display`):** `Instrument Serif` (with `Georgia, serif` fallback) — editorial forensic case-file headlines and specimen titles.
- **Data & UI (`--font-mono`):** `IBM Plex Mono` (with `Cascadia Mono, Consolas, monospace` fallback) — telemetry, MIME headers, byte spans, SHA-256 hashes, policy rules.
- **Tabular numerals:** Applied globally on telemetry, counts, offsets, and timestamps via `font-variant-numeric: tabular-nums`.

## 4. Motion Vocabulary

- **Easing family (1 only):** `--ease-instrument: cubic-bezier(0.22, 1, 0.36, 1)` — crisp physical instrument settle with zero bounce.
- **Duration tiers (3 only):**
  - `--dur-snap: 90ms` — mechanical toggle switches, tab detents, focus transitions.
  - `--dur-sweep: 220ms` — UV flood shutter toggle, specimen docket transitions, trace row highlight.
  - `--dur-inspect: 420ms` — containment stamp settle and evidence reveal.
- **Reduced motion (`prefers-reduced-motion: reduce` and `[data-reduced-motion="true"]`):** Collapses all transitions to `0ms` and replaces cursor-swept spotlight animation with full-sheet static UV flood toggling so zero information depends on motion.

### What Each Animation Communicates

1. **UV Lamp Cone Sweep (pointer/keyboard-tracked mask, 60fps):** Moving the UV beam over ordinary-looking evidence reveals hidden HTML injection instructions that were optically invisible at rest, communicating that untrusted text carries concealed control payloads undetectable to casual inspection. Its smooth radial aperture mimics a physical forensic lamp so the viewer sees the exact DOM region and byte span (`taint[].span`) where contamination originates.
2. **Mechanical Switch Detent (`90ms`, `--ease-instrument`):** Crisp hairline transitions on specimen, variant (`v0`/`v1`/`v2`), and UV flood toggles communicate deterministic mode selection rather than generative softness. The instant snap anchors the user in a lab instrument before inspecting logs.
3. **Specimen & Trace Settle (`220ms` / `420ms`, `--ease-instrument`):** Switching between `v0`, `v1`, and `v2` settles the containment stamp (`COMPROMISED` vs `CONTAINED`) and highlights the decisive `policy_decision` row, showing whether contamination reached `canary_sink` or stopped at the policy boundary.
