# Module Analysis: roles

Layer: 2
File: src/llmc/roles.py
Status: analyzed

## Purpose

File-backed role registry. Discovers `.ai.md` role definition files in `roles/`,
associates optional per-role context overrides, and resolves which role to use
based on message tags.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `RoleRegistry` | class | Loads `.ai.md` files from a directory |
| `load_all()` | method | Returns dict `name → RoleDefinition` for all found roles |
| `resolve_for_tags(tags)` | method | Returns role name best matching given tag set |

## Contracts

### `load_all() -> dict[str, RoleDefinition]`
- Globs `*.ai.md` in `roles_dir`
- Name = stem before first `.` (e.g. `code_reviewer.ai.md` → `code_reviewer`)
- Context path = `roles_dir/_contexts/{name}.context.md` if that file exists

### `resolve_for_tags(tags: list[str]) -> str`
- Priority hierarchy: `{#review, #bug}` → `code_reviewer`; `{#architecture, #docs}` → `researcher`; `{#refactor, #code}` → `refactorer`
- Default fallback: `"researcher"`

## Integration Points

- Used by `subagents.py` to select role for spawned subprocess
