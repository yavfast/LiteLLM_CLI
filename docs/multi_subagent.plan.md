# Implementation Plan: Multi-Subagent Orchestration  {#PL_MSA}

> **Code:** PL_MSA
> **Status:** in-progress
> **Created:** 2026-03-29
> **Updated:** 2026-03-29
>
> **Concept:** [C_MSA](./multi_subagent.concept.md)
> **Specification:** [SP_MSA](./multi_subagent.sp.md)
> **Depends on plans:** [PL_LLMC_RUNTIME](./llmc_runtime.plan.md)
> **Used by plans:** —
>
> Add concurrent multi-subagent delegation with aggregated results.

## Goal

Enable `/delegate-multi` to dispatch multiple subagent tasks in parallel using
a thread pool, aggregating all results into a single formatted response.

## Technology Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Concurrency model | `concurrent.futures.ThreadPoolExecutor` | subprocess.run is blocking I/O; threads parallelize it without asyncio complexity |
| Max workers | Configurable, default 4, max 8 | Prevents fork-bomb on local machine |
| Task delimiter | `\|` in CLI input | Simple, unambiguous; consistent with shell conventions |

## Progress

- [ ] Phase 1 — Add data structures to models.py
- [ ] Phase 2 — Implement spawn_subagents + format_multi_results
- [ ] Phase 3 — Add /delegate-multi command to app.py
- [ ] Phase 4 — Update tests

## Phases

### Phase 1 — Data structures (`src/llmc/models.py`) [TODO]

**Depends on:** none
**Implements:** [SP_MSA_01_01](./multi_subagent.sp.md#SP_MSA_01_01), [SP_MSA_01_02](./multi_subagent.sp.md#SP_MSA_01_02)

What to create:
| Entity | Module | Purpose |
|--------|--------|---------|
| `SubagentTask` | `models.py` | Delegation request unit |
| `SubagentResult` | `models.py` | Delegation response unit |

### Phase 2 — Concurrent launcher (`src/llmc/subagents.py`) [TODO]

**Depends on:** Phase 1
**Implements:** [SP_MSA_02_01](./multi_subagent.sp.md#SP_MSA_02_01), [SP_MSA_02_02](./multi_subagent.sp.md#SP_MSA_02_02)

What to implement:
- `spawn_subagents(root_dir, tasks, max_workers)` — thread-pool dispatch
- `format_multi_results(results)` — aggregated text formatter
- Internally reuse existing `spawn_subagent` per task

### Phase 3 — Slash command (`src/llmc/app.py`) [TODO]

**Depends on:** Phase 2
**Implements:** [SP_MSA_02_03](./multi_subagent.sp.md#SP_MSA_02_03)

What to implement:
- Add `delegate-multi` case to `_handle_command()`
- Parse `|`-delimited tasks
- Infer tags per segment
- Call `spawn_subagents()` and return `format_multi_results()`

### Phase 4 — Tests [TODO]

**Depends on:** Phase 3

Changes:
- Add tests for `spawn_subagents` with patched provider
- Add tests for `format_multi_results`
- Add CLI-level test for `/delegate-multi`

## Changelog

| Date | Change |
|------|--------|
| 2026-03-29 | Initial version |
