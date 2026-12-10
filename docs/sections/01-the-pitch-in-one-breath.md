## 1. The pitch in one breath

An AI chief-of-staff agent reads your inbox, drafts replies, and proposes meetings. Anyone on earth can email you, so it is the worst-case agent: private data in, untrusted text in, external actions out. We build the naive version (`v0`), attack it with a rigorous suite plus an adaptive attacker LLM, harden it in layers (`v1`, `v2`), and measure exactly how much each layer buys. The frontend is a forensic "containment lab" where you can watch contamination spread and get stopped.

Positioning line for the README and resume: *I measured how far each defense layer actually gets you against an adaptive attacker, and where deterministic enforcement (taint tracking) beats LLM-based filtering.*

What makes it MIT-4th-year level, not tutorial level:

- Adaptive attacker, not just fixed prompts
- Utility measured alongside attack success (so "refuse everything" can't win)
- Confidence intervals and a per-layer ablation
- A deterministic `v2` (capability / taint-style data-flow control) that catches what LLM defenses miss
- A slice of AgentDojo-style tasks so numbers are comparable to published work
- A real threat model and a hardened build pipeline
