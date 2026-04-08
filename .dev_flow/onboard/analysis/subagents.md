# Module Analysis: subagents

Layer: 4
File: src/llmc/subagents.py
Status: analyzed

## Purpose

Lightweight subprocess-based subagent launcher. Spawns a second `llmc run` process
with an appropriate role and JSON output mode, then returns the response string.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `spawn_subagent(root_dir, task, tags, provider)` | function | Resolves role, spawns subprocess, returns response string |

## Contract

### `spawn_subagent(root_dir, task_description, tags, provider="mock") -> str`
- Input: task description string + semantic tags for role selection
- Resolves role name via `RoleRegistry.resolve_for_tags(tags)`
- Runs: `python -m llmc run {task} --role {name} --provider {provider} --json`
- CWD: `root_dir`
- On non-zero exit: returns error string with exit code and stderr
- On JSON parse error: returns raw stdout
- On success: returns `payload["response"]`

## Design

- Isolation: subagent has independent context (new process, starts fresh session)
- Blocking: synchronous `subprocess.run` — no async or streaming
- Provider: always `mock` by default to avoid API cost; caller can override

## Integration Points

- Called from `app.py` `/delegate` command
- Uses `RoleRegistry` from `roles.py`
