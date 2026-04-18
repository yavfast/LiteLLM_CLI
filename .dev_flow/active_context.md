# Dev-Flow Active Context

> **Last updated:** 2026-04-18
> **Session:** Implement: Tool & Command registries (PL_LLMC_REGISTRIES, all 9 phases)

## Current Work Item

| Field | Value |
|-------|-------|
| **Document** | `docs/registries.plan.md`, source tree (`src/llmc/tools/`, `src/llmc/shell.py`, `src/llmc/commands.py`, `app.py`, `cli.py`, `console.py`, `tui.py`) |
| **Pipeline phase** | `implement` — done; `test` — passed; awaiting `review` + commit approval |
| **Status** | plan → `completed`; code → all 9 phases [DONE]; 128/128 tests pass |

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
- [x] P1 Tool-registry scaffolding: `src/llmc/tools/_registry.py` (RuntimeContext, register_tool, build_registry, errors, BuiltinTool Protocol); `ToolRegistry` class moved here
- [x] P2 Tool migration: 4 tool modules under `src/llmc/tools/` each decorated with `@register_tool`; `ShellTool` moved to `src/llmc/shell.py`; `tools.py` deleted
- [x] P3 Auto-discovery: `ToolRegistry.default()` walks `llmc.tools` via `pkgutil.walk_packages`, skipping underscore-prefixed modules
- [x] P4 Command registry: `src/llmc/commands.py` — CommandDef, CommandRegistry, DuplicateCommandError, InvalidScopeError, `build_command_registry(app)`, `CLI_COMMAND_METADATA`, `assert_cli_metadata_matches`
- [x] P5 REPL dispatcher: `_handle_command` collapsed to registry.get; 13 `_cmd_*` methods extracted on LLMCApplication
- [x] P6 CLI subparsers: `cli.py` reads `CLI_COMMAND_METADATA` to add subparsers; dispatch via `registry.get(args.command).handler([])`
- [x] P7 /help rendering: `console.print_help(registry)` reads `registry.help_lines("repl")`; no hand-maintained string
- [x] P8 Registry tests: `tests/test_tool_registry.py` (11 new), `tests/test_command_registry.py` (19 new); full suite 128/128 pass
- [x] P9 TUI wiring checklist: docstring contract at top of `src/llmc/tui.py` — TUI command PR must read from registry
- [x] Smoke test: `python -m llmc --help` shows run/config/models; `app.command_registry.help_lines("repl")` renders all 13 entries
- [ ] Pre-commit review (subagent, clean context) — next step
- [ ] Propagate: update `llmc_runtime.sp.md` sections 7 & 10 if the impl surfaced any divergences from the spec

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

- 2026-04-18: Implement phase completed — PL_LLMC_REGISTRIES all 9 phases DONE. Tool registry with auto-discovery; Command registry unified across CLI + REPL; /help from registry; 30 new tests added (128/128 pass); TUI checklist in place. Plan → completed. Awaiting review + commit approval.
- 2026-04-18: Spec + Plan phases completed — extended [SP_LLMC_06_01]; added [SP_LLMC_06_06], [SP_LLMC_06_07], [SP_LLMC_09_03]; rewrote [SP_LLMC_09_01], [SP_LLMC_09_02]. Created `docs/registries.plan.md` (PL_LLMC_REGISTRIES) with 9 phases. Index updated.
- 2026-04-18: Concept phase completed — added [C_LLMC_02_07] Tool registry, [C_LLMC_02_08] Command registry; updated [C_LLMC_02_04], [C_LLMC_03_04]; refreshed `LiteLLM_CLI.concept.md` #12 and added #14.
- 2026-04-18: Concept work item opened (this session).
- 2026-04-13: Removed ContextConfig and percentage-based per-layer budget truncation.
- 2026-04-08: Removed MockProvider. litellm is now required dependency.
