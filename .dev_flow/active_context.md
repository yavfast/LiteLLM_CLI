# Dev-Flow Active Context

> **Last updated:** 2026-04-13
> **Session:** Fix: Remove percentage budget allocation

## Current Work Item

| Field | Value |
|-------|-------|
| **Document** | `docs/llmc_runtime.concept.md`, `docs/llmc_runtime.sp.md` — four-layer budget |
| **Pipeline phase** | `fix` — awaiting commit approval |
| **Status** | `review-passed` |

## Current Task

Removed the "four-layer percentage budget" concept. `ContextConfig` (with `system_core_pct`, `project_state_pct`, `topic_context_pct`, `active_window_pct`) and its per-layer `_truncate_to_budget` enforcement were never planned and have been eliminated.

### Changes Summary

- **config.py**: Deleted `ContextConfig` dataclass; removed `context: ContextConfig` field from `AppConfig`
- **models.py**: Removed `budget_pct: int` from `ContextLayer`
- **context.py**: Removed per-layer `_truncate_to_budget` calls and the method itself; renamed local `budget` → `token_budget` for clarity; added comment that layers are not truncated
- **console.py**: Removed "Budget %" column from `/context` display
- **docs**: Updated `llmc_runtime.concept.md`, `llmc_runtime.sp.md`, `LiteLLM_CLI.concept.md`

## Progress State

- [x] Analyze scope
- [x] Implement changes
- [x] Run tests — 93/93 passed
- [x] Pre-commit review — passed (0 blocking, 3 warnings; 2 addressed)
- [ ] Await user commit approval

## Blocking Issues

None.

## Relevant Context

| Type | Name / Path | Note |
|------|-------------|------|
| Concept | [docs/llmc_runtime.concept.md](docs/llmc_runtime.concept.md) | C_LLMC_01_01, C_LLMC_02_01 updated |
| Spec | [docs/llmc_runtime.sp.md](docs/llmc_runtime.sp.md) | SP_LLMC_01_04, SP_LLMC_03_01 updated |

## Recent Changes

- 2026-04-13: Removed ContextConfig and percentage-based per-layer budget truncation.
- 2026-04-08: Removed MockProvider. litellm is now required dependency.
