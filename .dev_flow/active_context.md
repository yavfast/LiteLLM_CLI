# Dev-Flow Active Context

> **Last updated:** 2026-04-08
> **Session:** Fix: Remove MockProvider

## Current Work Item

| Field | Value |
|-------|-------|
| **Document** | `docs/llmc_runtime.sp.md` — SP_LLMC_05_02 MockProvider |
| **Pipeline phase** | `fix` — awaiting commit approval |
| **Status** | `review-passed` |
| **Traceable ID** | `SP_LLMC_05_02` |

## Current Task

Removed MockProvider entirely from the codebase. litellm is now required — resolve_provider
raises RuntimeError with install instructions if litellm is missing.

### Changes Summary

- **providers.py**: Deleted MockProvider class (90+ lines), removed mock from resolve_provider and list_available_models
- **app.py**: Removed provider_override parameter, removed mock/ prefix check for preflight, /delegate uses current_model
- **cli.py**: Removed --provider flag entirely
- **subagents.py**: Default provider "mock" -> "auto", uses --model flag instead of --provider
- **models.py**: SubagentTask.provider default "mock" -> "auto"
- **context.py**: Removed "#mock" from _SKIP_TOPIC_TAGS
- **tests**: Deleted test_builtin_tool_usage.py, rewrote test_cli.py with FakeProvider, updated 6 test files

## Progress State

- [x] Analyze root cause and scope
- [x] Plan removal
- [x] Implement changes (providers, app, cli, subagents, models, context)
- [x] Update tests
- [x] Run tests — 87/87 passed
- [x] Pre-commit review — passed (0 blocking, 1 warning: docs need update)
- [ ] Await user commit approval
- [ ] Propagate: update docs (concept, spec, plan files still reference MockProvider)

## Blocking Issues

None.

## Relevant Context

| Type | Name / Path | Note |
|------|-------------|------|
| Spec | [docs/llmc_runtime.sp.md](docs/llmc_runtime.sp.md) | SP_LLMC_05_02 needs update |
| Concept | [docs/llmc_runtime.concept.md](docs/llmc_runtime.concept.md) | References mock fallback |
| Plan | [docs/implementation_plan.md](docs/implementation_plan.md) | References mock provider |

## Recent Changes

- 2026-04-08: Removed MockProvider. litellm is now required dependency.
- 2026-04-08: Added LLM response to llm_context.md diagnostic file.
- 2026-04-08: Replaced `importance: float` with `ContentScores` (17 params).
- 2026-03-29: Added `ShellExecuteTool` builtin tool (`SP_LLMC_06_05`).
