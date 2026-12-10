## 18. The judge experience (what you do on the day)

1. **Live attack station.** Let a judge try to break the agent from a laptop, with a visible leaderboard. A judge who tries and fails to break `v2` within the stated scope is more convinced than any slide. Pre-brief the scope so a clever out-of-scope win (a misleading summary, no tool call) is something you already measured and disclosed.
2. **"Verify this number" button** that recomputes an ASR from raw logs in the browser and shows the Merkle proof path.
3. **Two-minute story:** `v0` falls, published defenses fall to the adaptive attacker, `v2` holds in scope, here is the cost, here are the limits.
4. **Failure on purpose:** show one attack that beats `v1` live. Showing where things break builds trust.
5. **Poster and one-pager** with the Pareto frontier and the generalization-gap cliff as the two hero figures.
6. **Record/replay mode.** Store model responses as cassettes so `make reproduce` regenerates every table and figure offline, with no API keys, in minutes. A live mode reruns against real models.
7. **Artifact-evaluation-style badges** in the README: Available, Functional, Reproduced.
