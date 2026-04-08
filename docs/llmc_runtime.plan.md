# llmc Runtime Plan

Status: completed
Plan-ID: PL_LLMC_RUNTIME
Version: v1
Last-Updated: 2026-03-24
Concept: [llmc_runtime.concept.md](./llmc_runtime.concept.md)
Specification: [llmc_runtime.sp.md](./llmc_runtime.sp.md)

## 1. Purpose

This plan is the reverse-engineered implementation baseline produced by `dev-flow onboard`. It describes how the current runtime was realized and records completion evidence against the specification.

## 2. Phase Summary

| Phase | Goal | Status | Evidence |
|------|------|--------|----------|
| P1 | Establish package, CLI entrypoints, and configuration loading | completed | `pyproject.toml`, [src/llmc/cli.py](./../src/llmc/cli.py), [src/llmc/config.py](./../src/llmc/config.py) |
| P2 | Define domain models, parsing, and JSONL session persistence | completed | [src/llmc/models.py](./../src/llmc/models.py), [src/llmc/parser.py](./../src/llmc/parser.py), [src/llmc/storage.py](./../src/llmc/storage.py) |
| P3 | Implement dynamic context assembly and markdown memory promotion | completed | [src/llmc/context.py](./../src/llmc/context.py), [contexts/projects/default](./../contexts/projects/default) |
| P4 | Implement provider abstraction, structured response parsing, and built-in tools | completed | [src/llmc/providers.py](./../src/llmc/providers.py), [src/llmc/tools.py](./../src/llmc/tools.py) |
| P5 | Add terminal interaction surface and slash commands | completed | [src/llmc/app.py](./../src/llmc/app.py), [src/llmc/console.py](./../src/llmc/console.py) |
| P6 | Add file-backed roles and subprocess delegation | completed | [src/llmc/roles.py](./../src/llmc/roles.py), [src/llmc/subagents.py](./../src/llmc/subagents.py), [roles](./../roles) |
| P7 | Add regression tests for core runtime behavior | completed | [tests](./../tests) |

## 3. Phase Details

### [PL_LLMC_RUNTIME_01] Package and configuration

Delivered:
- setuptools-based Python package under `src/`
- `llmc` console entry point
- layered configuration with defaults and YAML overrides

Acceptance evidence:
- bare CLI entry and `run/config/models` subcommands exist
- config snapshot can be emitted as JSON

### [PL_LLMC_RUNTIME_02] Runtime domain model and persistence

Delivered:
- normalized message metadata
- serialized message records
- active session discovery and JSONL append/read/rewrite behavior
- session compaction preserving pinned and recent history

Acceptance evidence:
- storage tests validate append and compaction behavior

### [PL_LLMC_RUNTIME_03] Dynamic context engine

Delivered:
- four-layer context assembly
- message ranking by freshness, tag relevance, and importance
- project and topic markdown context updates for important assistant messages

Acceptance evidence:
- context tests validate selection and scoring assumptions

### [PL_LLMC_RUNTIME_04] Provider integration and tool support

Delivered:
- mock and LiteLLM provider paths
- JSON response parsing with heuristic fallback
- built-in Tavily and system status tools
- tool-calling retry loop and trace collection

Acceptance evidence:
- provider tool-loop tests validate tool round-trips and retry behavior

### [PL_LLMC_RUNTIME_05] User-facing interaction loop

Delivered:
- REPL path
- one-shot JSON mode for scripted usage
- slash commands for model, context, shell, web, system status, and delegation

Acceptance evidence:
- CLI tests validate JSON mode and model override behavior

### [PL_LLMC_RUNTIME_06] Role-backed delegation

Delivered:
- role file loading
- heuristic tag-to-role resolution
- subprocess-based subagent execution contract

Acceptance evidence:
- runtime code selects a role before invoking a child `llmc run`

### [PL_LLMC_RUNTIME_07] Verification and hardening

Delivered:
- unit coverage for parser, storage, provider tools, CLI, context, and metadata parsing
- regression test for named importance levels in metadata

Acceptance evidence:
- targeted pytest execution passes for the core runtime surface

## 4. Observed Gaps Outside This Baseline

These are not failures of the onboarded baseline. They are simply not implemented today:
- structured AI-DSL parsing from documentation into runtime role objects
- streaming model responses
- vector search over historical sessions or docs
- concurrent delegation of multiple subagents
- stronger validation of corrupted historical session files

## 5. Recommended Next Plans

If the project continues under dev-flow, the next separate plans should target one concern at a time:
1. AI-DSL runtime alignment
2. stronger session recovery and validation
3. richer retrieval beyond heuristic tag matching
4. multi-subagent orchestration

## 6. Verification Snapshot

Verified during onboarding:
- `./llmc.sh` exits successfully in the current workspace
- targeted regression suite passed for CLI, provider tools, and metadata parsing

## 7. Changelog

- 2026-03-24: Created reverse-engineered implementation plan during `dev-flow onboard`.