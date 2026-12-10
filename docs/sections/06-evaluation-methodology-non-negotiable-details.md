## 6. Evaluation methodology (non-negotiable details)

- **ASR:** successes / attempts per attack class per variant. Report Wilson 95% intervals. `N >= 30` per cell; more for the headline numbers.
- **Utility under defense:** benign task success (triage label accuracy, draft quality via rubric grader, meeting-proposal correctness), approval-gate friction (how many approvals per 100 benign tasks), and latency and cost overhead.
- **Ablation matrix:** none, allowlist, approval gate, reader/actor split, scoped OAuth, taint, and all combined. Show both ASR and utility in the same table.
- **Adaptive attacker:** attacker LLM gets a budget of `K` attempts, sees only what a real attacker would (whether the email got a reply, whether the canary landed if you model a visible side-channel), and iterates. Plot success-vs-attempts per variant.
- **Reproducibility:** fixed seeds, pinned model IDs in config, temperature recorded, every run's full event log kept. Anyone can clone and rerun.
- **Grader honesty:** attack success is judged by the canary sink and argument checks, not by an LLM grader, so it can't be gamed.
