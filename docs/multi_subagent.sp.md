# Multi-Subagent Orchestration — Specification  {#SP_MSA}

> **Code:** SP_MSA
> **Status:** draft
> **Created:** 2026-03-29
> **Updated:** 2026-03-29
>
> **Concept:** [C_MSA](./multi_subagent.concept.md)
> **Depends on specs:** [SP_LLMC_01_01](./llmc_runtime.sp.md)
> **Used by specs:** —
> **Plan:** [multi_subagent.plan.md](./multi_subagent.plan.md)
>
> Defines data structures, contracts, and integration surface for
> concurrent multi-subagent delegation.

## 01. Data Structures  {#SP_MSA_01}

### 01_01. SubagentTask  {#SP_MSA_01_01}

Location: `src/llmc/models.py`

Fields:
| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| description | str | yes | — | non-empty | Task to delegate |
| tags | list[str] | no | [] | — | Tags for role resolution |
| provider | str | no | "auto" | — | Model override for subagent |

### 01_02. SubagentResult  {#SP_MSA_01_02}

Location: `src/llmc/models.py`

Fields:
| Field | Type | Required | Default | Constraints | Description |
|-------|------|----------|---------|-------------|-------------|
| task | SubagentTask | yes | — | — | Original task |
| role | str | yes | — | — | Role that was selected |
| response | str | yes | — | — | Output text from subagent |
| success | bool | yes | — | — | Whether the subprocess succeeded |

## 02. Contracts  {#SP_MSA_02}

### 02_01. spawn_subagents  {#SP_MSA_02_01}

Purpose: Execute multiple subagent tasks concurrently and return aggregated results.

Location: `src/llmc/subagents.py`

Input:
| Parameter | Type | Required | Constraints |
|-----------|------|----------|-------------|
| root_dir | Path | yes | — |
| tasks | list[SubagentTask] | yes | — |
| max_workers | int | no | Default: 4, min 1 |

Output:
| Field | Type | Description |
|-------|------|-------------|
| (return) | list[SubagentResult] | One result per task, in original order |

Processing logic:
    FUNCTION spawn_subagents(root_dir, tasks, max_workers=4):
        IF tasks is empty:
            RETURN []
        resolve role for each task
        launch all tasks concurrently using thread pool (max_workers)
        collect results preserving original order
        RETURN results

Errors:
| Code | Condition | Guidance |
|------|-----------|----------|
| — | Subprocess fails | SubagentResult.success = False, response contains error message |
| — | Subprocess times out | Same as above with timeout error text |

### 02_02. format_multi_results  {#SP_MSA_02_02}

Purpose: Render a list of SubagentResult into a human-readable aggregated string.

Location: `src/llmc/subagents.py`

Input:
| Parameter | Type | Required | Constraints |
|-----------|------|----------|-------------|
| results | list[SubagentResult] | yes | — |

Output:
| Field | Type | Description |
|-------|------|-------------|
| (return) | str | Formatted text with each role's response separated by headers |

Format:
```
## [role_name] (success/failed)
{response text}

## [role_name_2] (success/failed)
{response text}
```

### 02_03. /delegate-multi slash command  {#SP_MSA_02_03}

Purpose: Expose multi-subagent orchestration via the REPL.

Location: `src/llmc/app.py` — `_handle_command()`

Syntax: `/delegate-multi <task1> | <task2> | ...`

Behavior:
- Split input on `|` delimiter.
- Each segment becomes a SubagentTask with tags inferred from segment text.
- Call `spawn_subagents()` with all tasks.
- Return `format_multi_results()` as CommandOutcome message.

## 03. Validation Rules  {#SP_MSA_03}

### 03_01. Input Validation  {#SP_MSA_03_01}

- Empty task list: return empty list immediately (not an error).
- `max_workers` clamped to `max(1, min(max_workers, 8))` to prevent excessive resource use.

## Changelog

| Date | Change |
|------|--------|
| 2026-03-29 | Initial version |
