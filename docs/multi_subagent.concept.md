# Multi-Subagent Orchestration  {#C_MSA}

> **Code:** C_MSA
> **Status:** draft
> **Created:** 2026-03-29
> **Updated:** 2026-03-29
> **Author:** agent
>
> **Depends on:** [C_LLMC_01_01](./llmc_runtime.concept.md)
> **Used by:** —
> **Specification:** [SP_MSA](./multi_subagent.sp.md)
> **Plan:** [multi_subagent.plan.md](./multi_subagent.plan.md)
>
> Enable parallel delegation of multiple subagent tasks with aggregated results,
> replacing the current serial single-subprocess model.

## 1. Philosophy  {#C_MSA_01}

### 1.1. Core Principle  {#C_MSA_01_01}

The current `/delegate` command spawns exactly one subprocess and blocks until it
completes. For tasks that benefit from multiple perspectives (e.g., research by
one role + code review by another) or batch analysis, serial execution is
unnecessarily slow.

Multi-subagent orchestration allows the caller to dispatch N independent subagent
tasks in parallel and receive an aggregated result.

### 1.2. Design Constraints  {#C_MSA_01_02}

- Process-level isolation between subagents is preserved (each remains a
  separate `llmc run` invocation).
- No shared state between concurrent subagents — each gets its own session.
- The orchestrator (parent) remains synchronous from the user's perspective:
  it blocks until all subagents finish.
- Maximum concurrency is bounded to avoid resource exhaustion (configurable cap).
- Must work with any LiteLLM-supported provider.

## 2. Domain Model  {#C_MSA_02}

### 2.1. Key Entities  {#C_MSA_02_01}

- **SubagentTask** — a unit of work with a task description and target tags
  (determines which role is selected).
- **SubagentResult** — the output from a single subagent: response text,
  role used, success/failure status.
- **OrchestratedRun** — a batch of SubagentTasks dispatched together;
  collects SubagentResults as they complete.

### 2.2. Data Flows  {#C_MSA_02_02}

```
user sends /delegate-multi or programmatic call
    ↓
orchestrator parses task list
    ↓
┌─────────────────────────────────────┐
│  subprocess 1 (role A)  ──→ result  │
│  subprocess 2 (role B)  ──→ result  │  (concurrent)
│  subprocess 3 (role C)  ──→ result  │
└─────────────────────────────────────┘
    ↓
orchestrator aggregates results
    ↓
formatted summary returned to user
```

## 3. Mechanisms  {#C_MSA_03}

### 3.1. Core Algorithm  {#C_MSA_03_01}

1. Receive a list of (task_description, tags) pairs.
2. For each pair, resolve the role and prepare the subprocess command.
3. Launch all subprocesses concurrently using a thread pool (bounded by max_workers).
4. Collect results as each subprocess completes.
5. Format an aggregated response listing each role's output.

### 3.2. Edge Cases  {#C_MSA_03_02}

- One or more subagents fail: failures are included in the aggregated result
  with error details; successful results are not discarded.
- Empty task list: return immediately with a no-op message.
- All subagents fail: return aggregated errors.
- Timeout: enforced per subprocess; timed-out agents are reported as failures.

## 4. Integration Points  {#C_MSA_04}

### 4.1. Dependencies  {#C_MSA_04_01}

Extends [C_LLMC_01_05](./llmc_runtime.concept.md) (lightweight delegation).
Reuses the existing `spawn_subagent` contract internally but wraps it in a
concurrent executor.

### 4.2. API Surface  {#C_MSA_04_02}

- New `spawn_subagents()` function in the subagents module.
- New `/delegate-multi` slash command in the application.

## Changelog

| Date | Change |
|------|--------|
| 2026-03-29 | Initial version |
