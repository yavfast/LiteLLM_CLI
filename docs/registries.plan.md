# Tool & Command Registries — Implementation Plan

Status: completed
Plan-ID: PL_LLMC_REGISTRIES
Version: v1
Created: 2026-04-18
Last-Updated: 2026-04-18
Concept: [llmc_runtime.concept.md](./llmc_runtime.concept.md) — [C_LLMC_02_07](./llmc_runtime.concept.md), [C_LLMC_02_08](./llmc_runtime.concept.md)
Specification: [llmc_runtime.sp.md](./llmc_runtime.sp.md) — [SP_LLMC_06_01](./llmc_runtime.sp.md), [SP_LLMC_06_06](./llmc_runtime.sp.md), [SP_LLMC_06_07](./llmc_runtime.sp.md), [SP_LLMC_09_03](./llmc_runtime.sp.md)
Inspiration: [ext_adoption/hermes-agent.md §1, §2](./ext_adoption/hermes-agent.md)

## 1. Purpose

Migrate llmc from the current hand-wired tool/command dispatch to two
declarative registries:

- `src/llmc/tools/` package — each tool in its own module, self-registered at import time
- `src/llmc/commands.py` — single `CommandDef` list consumed by CLI, REPL, and TUI

The plan must land **before** the TUI merges; otherwise a third surface
will entrench the duplication the command registry exists to eliminate.

## 2. Success Criteria

- Registry round-trip for tools: adding a new `src/llmc/tools/<name>.py`
  with `@register_tool` is the ONLY edit needed for that tool to appear in
  `AVAILABLE_TOOLS` prompt block, REPL `/web`/`/status`-style calls, and
  provider function-calling.
- Single-source-of-truth for commands: renaming a command or adding an
  alias requires exactly one edit; CLI argparse help, REPL `/help`,
  completion, and TUI dispatch pick it up automatically.
- Existing tests pass unchanged. New tests cover the registry contracts
  defined in [SP_LLMC_06_06], [SP_LLMC_06_07], [SP_LLMC_09_03].
- No public behavior regression: all currently registered tools keep
  their names, schemas, and outputs; all slash commands keep their
  existing behavior (aliases, defaults, errors).

## 3. Phase Summary

| Phase | Goal | Depends on | Status | Deliverable |
|-------|------|------------|--------|-------------|
| P1 | Tool-registry scaffolding | — | [DONE] | `src/llmc/tools/_registry.py` (RuntimeContext, register_tool, build_registry, DuplicateToolError, ToolRegistrationError) |
| P2 | Migrate existing tools into the package | P1 | [DONE] | `tools/{current_datetime,shell_execute,system_status,web_search_tavily}.py`; `tools.py` removed; `ShellTool` → `src/llmc/shell.py` |
| P3 | Swap `ToolRegistry.default` to auto-discovery | P2 | [DONE] | `pkgutil.walk_packages`-backed discovery; `is_idempotent()` exposed |
| P4 | Introduce `CommandDef` and `CommandRegistry` | — | [DONE] | `src/llmc/commands.py` — dataclass, registration, lookup, help_lines, error types, `assert_cli_metadata_matches` |
| P5 | Port REPL `_handle_command` to registry dispatch | P4 | [DONE] | `app.py` REPL dispatcher collapsed to `registry.get(name)`; handlers extracted as `_cmd_*` methods |
| P6 | Port CLI argparse to registry (scope=`cli`) | P4 | [DONE] | `cli.py` iterates `CLI_COMMAND_METADATA`; single registry handler call for every cli-scope command |
| P7 | Render `/help` from `registry.help_lines` | P4, P5 | [DONE] | `console.py` `print_help(command_registry)` — no hand-maintained string |
| P8 | Add registry tests | P1–P7 | [DONE] | `tests/test_tool_registry.py` (+11), `tests/test_command_registry.py` (+19); 128/128 tests pass |
| P9 | TUI wiring checklist | P4 | [DONE] | Header docstring in `src/llmc/tui.py` enumerating contract for future TUI command PR |

## 4. Phase Details

### [PL_LLMC_REGISTRIES_01] Tool registry scaffolding

- create `src/llmc/tools/` package (convert current `tools.py` → `tools/__init__.py` temporarily re-exporting types for in-flight callers)
- add `src/llmc/tools/_registry.py`:
  - `RuntimeContext` dataclass (`root_dir`, `config`, `env`)
  - `register_tool(name, *, idempotent=False, factory)` decorator
  - module-level `_REGISTRATIONS` list keyed on `(name, module)`
  - `build_registry(ctx) -> ToolRegistry` invoking all factories
  - error types: `DuplicateToolError`, `ToolRegistrationError`
- leave the legacy `ToolRegistry` class alive for P2 migration — new paths go through `build_registry`

Acceptance: unit test imports `_registry`, registers a fake tool, builds
the registry, asserts presence; duplicate-name test raises.

### [PL_LLMC_REGISTRIES_02] Migrate existing tools

- one submodule per tool, each with `@register_tool(name=..., idempotent=...)`:
  - `tools/current_datetime.py` — `idempotent=True`
  - `tools/system_status.py` — `idempotent=True`
  - `tools/web_search_tavily.py` — `idempotent=True`
  - `tools/shell_execute.py` — `idempotent=False`
- move `ShellTool` (the `subprocess.run` wrapper used by `/shell`) to `src/llmc/shell.py` — it is not a registered tool, it is infrastructure for the `shell_execute` tool *and* the `/shell` command
- verify schemas unchanged byte-for-byte by golden-file snapshot in tests
- delete the old hand-coded list in `tools.py`; keep `ToolRegistry` only as the public facade around `_registry.build_registry`

Acceptance: existing `tests/test_provider_tools.py` passes without changes.

### [PL_LLMC_REGISTRIES_03] Auto-discovery

- `ToolRegistry.default(root_dir)` walks `llmc.tools` via `pkgutil.walk_packages(llmc.tools.__path__)`
- skip submodules whose name starts with `_` (so `_registry.py` is excluded)
- import order alphabetical → schemas list stable across runs
- add `tools/__init__.py` doc comment explaining: "adding a tool = drop a module here"

Acceptance: new test drops a fixture tool into a temporary sub-package and asserts it appears in `names()` without edits to any other file.

### [PL_LLMC_REGISTRIES_04] Command registry

- new module `src/llmc/commands.py`:
  - `CommandDef` dataclass matching [SP_LLMC_09_03]
  - `CommandRegistry` class with `register`, `get`, `by_scope`, `help_lines`, `completer`
  - error types: `DuplicateCommandError`, `InvalidScopeError`
  - module-level `COMMAND_REGISTRY = CommandRegistry()` singleton
- do not implement handlers yet — just the plumbing; tests validate the plumbing in isolation

Acceptance: pure unit tests for register/get/by_scope/duplicate/invalid-scope.

### [PL_LLMC_REGISTRIES_05] REPL dispatcher migration

- extract each branch of `_handle_command` into a module-level handler function (same `(app, args) -> CommandOutcome` shape; `app` bound via a closure or passed as first arg)
- declare every existing slash command as a `CommandDef` in `src/llmc/commands.py` with `scopes` set appropriately (most are `{"repl"}`; `models` is `{"cli","repl"}`)
- `_handle_command` body collapses to: look up in registry, dispatch, fallback unknown-command message — no `if/elif` chain
- preserve: argument shapes, approval flow for `/shell`, error messages, `should_exit`, `show_context`

Acceptance: existing REPL-path tests pass; new tests assert each slash command goes through the registry (mock registry, assert `get` called with expected name).

### [PL_LLMC_REGISTRIES_06] CLI argparse from registry

- `build_parser()` in `cli.py` iterates `CommandRegistry.by_scope("cli")` and constructs subparsers
- per-command argparse config (nargs, defaults) declared as a small adapter next to each `CommandDef` — kept thin, not a second source of truth
- the bare-invocation REPL entry remains hand-wired (not a command)

Acceptance: `llmc run ... --json`, `llmc config`, `llmc models` all behave as today; CLI `--help` text matches registry `help`.

### [PL_LLMC_REGISTRIES_07] `/help` rendering from registry

- `Console.print_help` reads `CommandRegistry.help_lines("repl")` and renders — no hard-coded lines
- formatting layer (colors, columns) stays in console.py

Acceptance: visual check; snapshot test on the plain text of `/help`.

### [PL_LLMC_REGISTRIES_08] Test coverage

Target tests:
- `tests/test_tool_registry.py` — registration, duplicate error, factory mismatch, auto-discovery end-to-end
- `tests/test_command_registry.py` — register/get/aliases/duplicate/invalid-scope/help_lines/completer composition
- `tests/test_help_rendering.py` — snapshot for `/help`
- regression: existing `test_cli.py`, `test_provider_tools.py` pass unchanged

Acceptance: `pytest` passes; coverage for both registry modules ≥ 90% lines.

### [PL_LLMC_REGISTRIES_09] TUI wiring checklist

- add a comment block at the top of `src/llmc/tui.py` listing the contract: TUI dispatcher must read `CommandRegistry.by_scope("tui")` and must not declare its own command table
- this phase produces only a checklist; the TUI feature branch is responsible for honoring it when it merges

Acceptance: checklist present in `tui.py`; reviewer of the TUI PR can trivially verify compliance.

## 5. Technology Decisions

| Area | Choice | Rationale |
|------|--------|-----------|
| Auto-discovery mechanism | `pkgutil.walk_packages` on the `llmc.tools` package | stdlib-only; no extra dependency; behavior is deterministic and already familiar to Python authors |
| Tool factory style | zero-argument-free factory `(ctx: RuntimeContext) -> BuiltinTool` | explicit dependency injection without per-tool constructor signatures; decouples registration from env/config access |
| Command registry location | single module `src/llmc/commands.py` | the whole command catalog fits on one screen — one-file review is the point; decorator-style registration scattered across files is rejected for this phase |
| `DuplicateToolError` / `DuplicateCommandError` behavior | raise at import | surfacing at runtime would allow broken deploys; startup-fail-fast is cheaper to debug |
| `current_datetime` tool | migrates with `idempotent=True` | the spec dedup whitelist ([SP_LLMC_05_03]) already names it idempotent; keep the declaration near the tool |
| TUI integration | checklist-only in this plan | TUI implementation is an unrelated feature branch; avoid scope creep |

## 6. Out of Scope

- new tools, new commands, approval system, plugin loader, permission scopes — all deliberately deferred
- replacing preflight heuristic ([C_LLMC_02_04]) — unchanged
- reshaping the provider loop — unchanged

## 7. Risks and Mitigations

| Risk | Mitigation |
|------|------------|
| Behavior drift during migration (tool schemas subtly change) | golden-file snapshot of `registry.schemas()` captured before migration; compared after each phase |
| Handler extraction breaks `/model` interactive flow or `/shell` approval | each slash handler migrates with its own targeted test first |
| `pkgutil.walk_packages` surprises (namespace packages, `.pyc` caches) | restrict to `llmc.tools.__path__`; add explicit unit test for discovery of a fixture submodule |
| TUI PR forgets to read the registry | checklist comment in `tui.py`; reviewer gate |

## 8. Verification

After each phase:
- run targeted unit tests
- run the full suite before completing P5 and P8

Live verification (manual, end of P8):
- `llmc` REPL: `/help`, `/web "weather"`, `/status`, `/shell ls`, `/model` — all behave as pre-migration
- `llmc run "..."` and `llmc config`, `llmc models` — unchanged CLI output

## 9. Changelog

- 2026-04-18: All 9 phases completed. Tool registry (4 tools auto-discovered, is_idempotent flag honored). Command registry (13 CommandDef entries, unified REPL+CLI dispatch, `/help` from registry). 30 new tests passing (128/128 total). TUI checklist docstring in place for the upcoming TUI command PR. Status → completed.
- 2026-04-18: created from [C_LLMC_02_07] and [C_LLMC_02_08] after the concept phase completed this morning.
