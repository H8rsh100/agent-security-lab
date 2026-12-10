## 20. Hostile Q&A cheat sheet (one-line answers to rehearse)

1. **Isn't this CaMeL?** The policy architecture is CaMeL-inspired and credited; our contribution is the evaluation protocol, human data, and verifiable benchmark on a realistic inbox agent.
2. **Adaptive attacks broke 12 defenses. Why trust yours?** We expect LLM-based layers to fall and test that; the claim is limited to the deterministic policy layer, with attacker budgets stated and human attackers included.
3. **Do you guarantee security?** We guarantee a specific invariant on tool-call arguments in the policy layer under stated assumptions; attacks that cause no tool call are measured separately and not claimed as solved.
4. **Why not just disable sending?** That's one extreme point on our Pareto frontier; we show what it costs in utility.
5. **Maybe your attacks are just weak.** `v0` is breached across three backbones, the human CTF set is the strongest-known attacker class, and attack validity is checked against the undefended agent.
6. **Sample independence?** Variants share templates, so we use cluster bootstrap by template and permutation tests with Holm correction.
7. **Cherry-picking?** Pre-registered plan, every run logged, a Merkle-committed ledger, and a browsable full corpus.
8. **Model drift?** Pinned IDs, dated runs, and replayable recorded responses.
9. **Why synthetic mail?** Safety and reproducibility; realism is validated with messy MIME, public-corpus statistics, and an AgentDojo-style slice.
10. **Won't people just click approve?** We measured it in the CTF study and report the rate, plus the effect of the provenance UI.
11. **What would break v2?** Policy bugs, interpreter flaws, laundering through allowed channels, social engineering of the human approver, and non-tool-call manipulation; all listed in the residual-risk register.
12. **What's new compared to existing taint-monitoring tools?** They are tooling; we contribute measurement rigor, human data, held-out evaluation, and a verifiable benchmark.
13. **Does it generalize beyond email?** The policy layer and benchmark adapter are tool-agnostic; we demonstrate on the AgentDojo-style slice and state the limits.
14. **Did you cheat with the attacker's knowledge?** The attacker's knowledge model is stated per experiment (black-box, defense-aware) and both are reported.
