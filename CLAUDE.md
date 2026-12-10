# Agent Security Lab

Source of truth: `docs/sections/INDEX.md` (index of `docs/HANDOFF.md`). Read ONLY the sections the current task names.
Rules:
- Mock world only; never connect real accounts or credentials.
- Fail closed on any policy, parse, or verification error.
- No provider hard-coding: all model calls go through `LLMClient` with cassette caching; default local Ollama for tests, Gemini free tier for cloud runs.
- Never claim "secure" without stating the threat model and scope.
- Work on ONE task at a time. Show passing tests, then stop and wait. Do not run the full eval matrix or any long loop unless asked.
