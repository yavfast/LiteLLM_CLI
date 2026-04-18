# Dev-Flow Active Context

> **Last updated:** 2026-04-18
> **Session:** Spec + Plan: Tool registry + Command registry

## Current Work Item

| Field | Value |
|-------|-------|
| **Document** | `docs/llmc_runtime.sp.md`, `docs/registries.plan.md` |
| **Pipeline phase** | `spec` + `plan` — done (awaiting user review) |
| **Status** | `active` spec, `in-progress` plan |

## Current Task

Zafiksuvaty u konceptakh llmc namir formuvaty tsentralʹni reestr instrumentiv
ta reestr komand (po analohiyi z hermes-agent). Motyvatsiya zadokumentovana v
[docs/ext_adoption/hermes-agent.md](../docs/ext_adoption/hermes-agent.md)
pp. §1 ta §2. Kontsept lyshe opysuye "shcho + chomu"; detali kontraktiv —
nastupna faza (`spec`), kod — `implement`.

### Scope

- `[C_LLMC_02_04]` Tool integration modes — add pointer to central registry.
- `[C_LLMC_02_07]` Tool registry with auto-registration — new concept section.
- `[C_LLMC_02_08]` Command registry as single source of truth — new concept section.
- `[C_LLMC_03_04]` Provider and tool boundary — note planned transition from
  `tools.py` module to `tools/` package and introduction of `commands.py`.
- `LiteLLM_CLI.concept.md` — refresh concept #12 (Dual Tool Integration Modes)
  to reference the registry, add concept #14 on Command Registry.

### Out of scope (subsequent phases)

- Contract details for `CommandDef`, `@register_tool` decorator signature,
  auto-discovery mechanism — goes into `/dev-flow spec`.
- File layout migration of `tools.py` → `tools/` package — goes into
  `/dev-flow plan`.
- No code changes in this phase.

## Progress State

- [x] Read adoption doc (§1, §2) and identify impacted concept IDs
- [x] Read current `llmc_runtime.concept.md` sections 4–5
- [x] Read current `LiteLLM_CLI.concept.md` concepts #12
- [x] Draft updates to `llmc_runtime.concept.md` — [C_LLMC_02_04] extended, new [C_LLMC_02_07], new [C_LLMC_02_08], [C_LLMC_03_04] forward note, changelog
- [x] Draft updates to `LiteLLM_CLI.concept.md` — concept #12 refreshed, new concept #14 added
- [x] Validate Concept→Spec gate — no contradictions, scope/non-goals bounded in both new sections, deps listed ([C_LLMC_02_04], [SP_LLMC_04_02], [SP_LLMC_05_03], [SP_LLMC_02_01])
- [x] Spec: extend [SP_LLMC_06_01] with entry-fields, invariants, lookup contract, errors
- [x] Spec: add [SP_LLMC_06_06] @register_tool decorator and [SP_LLMC_06_07] auto-discovery
- [x] Spec: rewrite [SP_LLMC_09_01], [SP_LLMC_09_02] as registry-derived; add [SP_LLMC_09_03] CommandDef + registry (fields, invariants, lookup, errors, verification, integration scenarios)
- [x] Spec self-validation: all fields typed, errors tabled, verification criteria per contract, invariants stated, cross-refs to C_LLMC_02_07 / C_LLMC_02_08
- [x] Plan: create `docs/registries.plan.md` — 9 phases, success criteria, tech decisions, risks
- [x] Plan→Code gate: all spec sections covered (SP_06_01, SP_06_06, SP_06_07, SP_09_03 → P1–P8), tech decisions documented, phase deps explicit
- [x] Index: `docs/_index.md` lists the new plan + adoption advisory
- [ ] Present to user → decide whether to continue to `/dev-flow implement PL_LLMC_REGISTRIES_01`

## Blocking Issues

None.

## Relevant Context

| Type | Name / Path | Note |
|------|-------------|------|
| Adoption | [docs/ext_adoption/hermes-agent.md](../docs/ext_adoption/hermes-agent.md) | §1 tool registry, §2 COMMAND_REGISTRY — rationale and concrete inspiration |
| Concept (target) | [docs/llmc_runtime.concept.md](../docs/llmc_runtime.concept.md) | [C_LLMC_02_04], new [C_LLMC_02_07], new [C_LLMC_02_08] |
| Concept (target) | [docs/LiteLLM_CLI.concept.md](../docs/LiteLLM_CLI.concept.md) | key concept #12 update + new #14 |
| Source (current tool registry) | [src/llmc/tools.py](../src/llmc/tools.py) | `ToolRegistry.default()` — hard-coded list; new concept calls for auto-registration |
| Source (current command dispatch) | [src/llmc/app.py](../src/llmc/app.py) | `_handle_command` — long `if/elif` chain; new concept calls for declarative registry |

## Recent Changes

- 2026-04-18: Spec + Plan phases completed — extended [SP_LLMC_06_01]; added [SP_LLMC_06_06], [SP_LLMC_06_07], [SP_LLMC_09_03]; rewrote [SP_LLMC_09_01], [SP_LLMC_09_02]. Created `docs/registries.plan.md` (PL_LLMC_REGISTRIES) with 9 phases. Index updated. Awaiting user review before `/dev-flow implement`.
- 2026-04-18: Concept phase completed — added [C_LLMC_02_07] Tool registry, [C_LLMC_02_08] Command registry; updated [C_LLMC_02_04], [C_LLMC_03_04]; refreshed `LiteLLM_CLI.concept.md` #12 and added #14.
- 2026-04-18: Concept work item opened (this session).
- 2026-04-13: Removed ContextConfig and percentage-based per-layer budget truncation.
- 2026-04-08: Removed MockProvider. litellm is now required dependency.
