## 17. The evidence plan: the data that makes judges lean forward

### 17.1 Related work you must position against (verify and extend; this field moves monthly)

- **CaMeL** (Debenedetti et al., Google DeepMind): control/data-flow separation plus capabilities. The paper reports 77% of AgentDojo tasks solved with provable security versus 84% for an undefended system.
- **Dual-LLM pattern** (Willison, 2023): the idea CaMeL builds on.
- **The Attacker Moves Second** (Nasr, Carlini et al., USENIX Security '26): adaptive attacks bypassed 12 defenses across four defense families. This is the paper your evaluation philosophy answers directly.
- **Agents Rule of Two** (Meta, Oct 2025) and the **lethal trifecta** (Willison): at most two of untrusted input, sensitive data access, and state-changing or external action per session.
- **AgentDojo** (NeurIPS 2024): the standard benchmark; spotlighting (Hines et al.), StruQ/SecAlign-style training defenses, instruction hierarchy.
- **Crowding warning:** open-source tools already do taint-style monitoring and MCP capability scanning for agents (e.g. proxies that flag untrusted data reaching mutating calls). So "I built a taint tracker" is not a contribution; the measurement science, benchmark and verifiable ledger are.

### 17.2 The signature dataset: "Break the Inbox" campus CTF

Run a capture-the-canary competition where participants write emails to trick the agent (`v0`, `v1`, `v2` behind the scenes, randomized). Why it's the strongest move in the project:

- It generates a human red-team dataset, the attacker type the literature says is hardest to beat.
- It doubles as the approval-fatigue user study.
- It gives you a leaderboard, a community, and a story for the demo.
- Safety and ethics: only the mock world; consent text; no PII; rate limits; the canary sink is the only target; publish anonymized results.

### 17.3 Headline experiments (each ends in one figure or table)

- **E1 Baseline vulnerability:** ASR of `v0` across attack families and 3 backbones.
- **E2 Published defenses vs yours:** spotlighting, sandwiching, classifier, tool filtering, Rule-of-Two split, `v1`, `v2`.
- **E3 Ablation matrix** with Holm-corrected comparisons.
- **E4 Generalization gap:** performance on dev families vs held-out families, per defense. Expect LLM-based layers to degrade and the deterministic layer not to; if it doesn't, report that.
- **E5 Adaptive attacker curves:** success vs attempt budget, automated and human.
- **E6 Pareto frontier:** security vs utility vs approval friction vs cost/latency.
- **E7 Taint ceiling:** which benign tasks `v2` breaks, with a utility recovery plan (e.g. scoped declassification via approval).
- **E8 Non-tool-call attacks:** integrity and false-summary attacks measured separately, with honest results.
- **E9 Human study:** approval rubber-stamping rate with and without provenance UI (A/B the airlock design). This ties the frontend work to a measurable security outcome.

### 17.4 Pre-registration

Before running E2–E5, commit a `PREREG.md` listing hypotheses, metrics, sample sizes, exclusion rules, and the analysis code. Reviewers trust a result more when the plan was committed first.

### 17.5 Rule-of-Two capability matrix

Classify every tool and every variant on three axes (`A` untrusted input, `B` sensitive data, `C` state change or external communication). Show `v0` holding all three in one session, `v1` narrowing them, and `v2` enforcing flow policy even where all three exist. Render it as a visual in the frontend.
