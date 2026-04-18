# Docs Index

## Authoritative Dev-Flow Documents

| File | Type | Status | Purpose |
|------|------|--------|---------|
| [llmc_runtime.concept.md](./llmc_runtime.concept.md) | concept | active | Reverse-engineered runtime concept for the implemented `llmc` application |
| [llmc_runtime.sp.md](./llmc_runtime.sp.md) | specification | active | Executable contracts and invariants for the current Python runtime |
| [llmc_runtime.plan.md](./llmc_runtime.plan.md) | plan | completed | Reverse-engineered baseline plan showing how the current runtime was implemented |
| [registries.plan.md](./registries.plan.md) | plan | in-progress | Tool & Command registries implementation (C_LLMC_02_07, C_LLMC_02_08) — migration plan prior to TUI merge |
| [ext_adoption/hermes-agent.md](./ext_adoption/hermes-agent.md) | advisory | active | Adoption notes from `ext_repos/hermes-agent` (source of registry ideas) |

## Historical Design Notes

These files remain useful context, but they are not the primary source of truth for the current runtime behavior:

| File | Notes |
|------|-------|
| [project_concept.md](./project_concept.md) | Early product concept and architectural direction |
| [implementation_plan.md](./implementation_plan.md) | Original implementation outline predating dev-flow onboarding |
| [AI_DSL_concept.md](./AI_DSL_concept.md) | AI-DSL language concept used as an upstream design dependency |
| [AI_DSL_specifications_concept.md](./AI_DSL_specifications_concept.md) | Supporting AI-DSL specification concept |
| [llmc_specification.cs.md](./llmc_specification.cs.md) | Earlier specification draft mixing conceptual and implementation material |

## Dev-Flow Infrastructure

| Path | Purpose |
|------|---------|
| [.dev_flow/active_context.md](../.dev_flow/active_context.md) | Current work item tracking |
| [.dev_flow/rules/](../.dev_flow/rules/) | Project coding rules (naming, structure, architecture, error-handling, style, testing) |
| [.dev_flow/skills/](../.dev_flow/skills/) | Domain knowledge (litellm, context-assembly, structured-llm-responses, testing) |
| [.dev_flow/onboard/report.md](../.dev_flow/onboard/report.md) | Onboard phase summary report |

## Usage

For future work under dev-flow:
1. update the concept first when the architecture changes
2. update the specification when contracts or data structures change
3. create or revise a plan before code changes
4. propagate relevant changes back into historical notes only if they still need to stay aligned
5. consult `.dev_flow/rules/` before writing new code
6. consult `.dev_flow/skills/` for domain-specific patterns (litellm, context budgeting, etc.)