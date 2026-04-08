# Dependency Layers

Generated: 2026-03-29

Modules are ordered from lowest to highest dependency depth.
Modules in the same layer are independent and can be analyzed in parallel.

## Layer 0 — Leaf Utilities (no project deps)

| Module | File |
|--------|------|
| `utils` | `src/llmc/utils.py` |
| `config` | `src/llmc/config.py` |

## Layer 1 — Core Data Model (depends on Layer 0 only)

| Module | File | Key Dependencies |
|--------|------|-----------------|
| `models` | `src/llmc/models.py` | `utils` |

## Layer 2 — Consumers of Models (depends on Layer 0–1)

| Module | File | Key Dependencies |
|--------|------|-----------------|
| `parser` | `src/llmc/parser.py` | `models`, `utils` |
| `storage` | `src/llmc/storage.py` | `models`, `utils` |
| `console` | `src/llmc/console.py` | `models` |
| `roles` | `src/llmc/roles.py` | `models` |

## Layer 3 — Complex Consumers (depends on Layer 0–2)

| Module | File | Key Dependencies |
|--------|------|-----------------|
| `context` | `src/llmc/context.py` | `config`, `models`, `utils` |
| `tools` | `src/llmc/tools.py` | `models`, `utils` |
| `providers` | `src/llmc/providers.py` | `config`, `models`, `parser` |

## Layer 4 — Agent Launchers (depends on Layer 2)

| Module | File | Key Dependencies |
|--------|------|-----------------|
| `subagents` | `src/llmc/subagents.py` | `roles` |

## Layer 5 — Application Orchestrator (depends on all layers)

| Module | File | Key Dependencies |
|--------|------|-----------------|
| `app` | `src/llmc/app.py` | All modules |

## Layer 6 — CLI Entrypoint

| Module | File | Key Dependencies |
|--------|------|-----------------|
| `cli` | `src/llmc/cli.py` | `app`, `providers` |
