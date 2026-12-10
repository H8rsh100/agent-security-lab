## 23. Compute and API budget plan (works on free tiers)

The lab's runtime LLM calls are separate from whatever coding agent builds it, and nothing here requires a paid Claude or OpenAI key. The design is provider-agnostic; the Claude Agent SDK mentioned earlier was a convenience, not a dependency.

- **LLM layer.** One `LLMClient` interface (chat, tool calling, structured output) with adapters: Gemini via the `google-genai` SDK, any OpenAI-compatible endpoint (this covers Ollama, vLLM, LM Studio for local models), and Anthropic as an optional extra. The agent loop is our own minimal tool-calling loop plus the MCP Python SDK client, so it works with any model that supports function calling. The backbone is a config value per run.
- **Backbones for the multi-model claim.**
  - **B1:** a Gemini Flash-class model on the free tier. Check Google AI Studio for current model names and limits; they change.
  - **B2:** a local open-weights instruct model through Ollama (a 7–9B model is a realistic laptop size; verify it supports tool calling before committing). This is the free, unlimited workhorse and the open-weights credibility point.
  - **B3 (optional):** a third model if you get credits (check the GitHub Student Developer Pack and your college's cloud programs for current offers).
- **Spend rules (each one saves quota):**
  1. Most of the evaluation needs no LLM. The canary sink, argument checks, taint policy, and statistics are deterministic code.
  2. LLMs only appear in four places: the agent, the quarantined reader, the adaptive attacker, and the rubric grader for draft quality.
  3. Cassettes everywhere. Every model call is cached by `(model, params, prompt hash)`, so nothing is paid for twice and results replay offline.
  4. Quota-aware scheduler. Runs queue, respect RPM and daily limits, and resume the next day. Free-tier daily quotas reset at midnight Pacific time and limits are per project, not per key.
  5. Tiered matrix. Smoke subset on every PR using the local model; the full matrix runs overnight, spread over days on the cloud model.
  6. Attacker budgets differ by backend: small on the cloud free tier, large on the local model. State both in every figure.
  7. Grading ladder: deterministic checks first, a local judge model second, a cloud judge only on a small calibration subset to measure agreement.
- **Free-tier cautions:**
  - Do not create extra keys or projects to dodge limits; the limits are per project and it violates the terms.
  - Free-tier prompts may be used by the provider to improve its products under its terms (verify the current terms). That is acceptable here only because everything is synthetic; never send real email or real credentials to any provider.
  - Preview and experimental models have tighter limits; prefer stable models for the headline numbers and record the exact model ID.
- **What this changes in the claims.** Reproduction from cassettes works offline with no keys. Live reruns need a Gemini key or a local Ollama install. If one backbone is much weaker at tool calling, report that as a finding and not as noise: weak models often make `v0` look safer because they fail to follow any instructions, so always report utility next to ASR.
