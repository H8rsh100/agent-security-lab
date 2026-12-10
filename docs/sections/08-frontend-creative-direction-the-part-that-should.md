## 8. Frontend: creative direction (the part that should hit hard)

Rule zero: nothing here looks like an AI-tool template. No purple-blue gradients, no glassmorphism cards, no chat bubbles, no Inter-on-white dashboard, no stock icon sets. Every screen should feel like it belongs to one specific, opinionated world.

The world: a forensic containment lab. The agent is a specimen, emails are samples, and contamination (taint) is a visible substance that spreads and gets contained. Think evidence-room paper, UV light, hazard signage, instrument panels. Tone: calm, precise, slightly ominous.

- **Palette direction:** warm near-black and aged-paper off-white as the base; taint rendered in one loud signal color (hazard amber or acid chartreuse, pick one and commit); "clean" data in a cold desaturated tone; blocked actions in a hard red used sparingly. One accent, used with discipline.
- **Type direction:** a characterful display face (an editorial serif or a condensed grotesque with attitude) for headlines, a precise mono for data and logs. Two families only. Set data in tabular numerals. Avoid the default-font look.

Signature moments (build these, in this priority order):

1. **The UV flashlight.** Your cursor is a UV lamp. Hidden-HTML attacks are literally invisible text in an email; sweep the lamp over the email and the hidden instruction fluoresces into view. This is the hero interaction and the single most shareable thing in the project. (Canvas or WebGL mask, text revealed through a shader or `mask-image` driven by pointer position.)
2. **Contamination flow.** The agent pipeline is drawn as a physical system (pipes, valves, or a circuit). Untrusted content enters as glowing taint particles, travels toward tool arguments, and at the policy gate it either passes (`v0`) or is stopped and dissolves (`v1`, `v2`). Particle system on the GPU (`three.js` or raw WebGL), driven by the real event log.
3. **Replay scrubber.** A timeline like a video editor: scrub through an attack run step by step, with `v0` and `v1` side by side on the same axis. Keyboard-scrubbable.
4. **The defense rack.** A hardware-rack panel of physical-feeling toggle switches, one per defense layer. Flip them and the ASR and utility readouts roll (odometer-style numerals) with confidence-interval bands. This is the ablation turned into an instrument you want to play with.
5. **The airlock (approval gate).** The human-approval screen designed as a real UX case study: recipient shown with provenance chips ("derived from untrusted email #214"), a diff against the allowlist, lookalike-domain highlighting, and friction that scales with risk so people don't rubber-stamp.
6. **The verdict page.** Scroll-choreographed story (`v0` falls, `v1` holds, adaptive attacker finds the gap, `v2` closes it), ending on the results table.

Craft standards (this is how it becomes a skills-builder):

- 60fps on a mid laptop; profile it. Offer a reduced-motion mode that keeps meaning (no information carried by motion alone).
- Full keyboard navigation and visible focus states; real contrast ratios; semantic HTML under the effects.
- A small, real design system: tokens for color, type, spacing, motion durations and easings; documented in `docs/design-notes.md`.
- Motion has a vocabulary: one easing family, 3 duration tiers, and every animation answers "what does this tell the viewer?"
- Responsive down to tablet; the hero moments degrade gracefully on touch (tap-and-hold lamp).

Suggested stack: Vite or Next.js with React and TypeScript, `three.js` (or `react-three-fiber`) for the particle flow, GSAP with ScrollTrigger for scroll choreography, `d3` for scales and layout math, Zustand for state, plain CSS with custom properties for tokens. Skip component-library defaults; if you borrow headless primitives for accessibility, restyle them completely.

Skills this builds: shaders and GPU particles, motion design and choreography, data visualization, interaction design for trust and security, design systems, performance profiling, accessibility.
