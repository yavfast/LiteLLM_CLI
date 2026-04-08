# Module Analysis: models

Layer: 1
File: src/llmc/models.py
Status: analyzed

## Purpose

All shared data structures for the application. Single source of truth for domain types.
No logic beyond serialization/deserialization and a few computed properties.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `MessageMeta` | dataclass | Message metadata: tags, summary, importance, context, tag_scores |
| `Message` | dataclass | Conversation message with meta, timestamps, pinning |
| `ContextLayer` | dataclass | Single context layer: name, budget_pct, content, token_count |
| `ContextAssembly` | dataclass | Full assembled context: budget, layers, active_tags |
| `SessionHandle` | dataclass | Session file reference: session_id, file_path |
| `ParsedInput` | dataclass | Parsed user input: text, file_refs, slash command flags |
| `StructuredLLMResponse` | dataclass | Decomposed JSON response from LLM |
| `CommandOutcome` | dataclass | Result from slash command handler |
| `ProviderResult` | dataclass | Raw result from LLM provider |
| `RoleDefinition` | dataclass | Loaded role file with optional context path |
| `ShellResult` | dataclass | Shell command output: stdout, stderr, exit_code |
| `_coerce_score(value, default)` | function | Coerces numeric/string importance/score values to float |

## Key Contracts

### `MessageMeta.from_dict(data) -> MessageMeta`
- Handles None input as empty dict
- Coerces `tag_scores` values via `_coerce_score`
- Named scores: `none=0.0, low=0.2, medium=0.5, high=0.8, critical=1.0`

### `Message.__post_init__()`
- Auto-computes `token_count` from content if not provided

### `Message.to_record() / from_record()`
- Round-trip serialization for JSONL storage

### `ContextAssembly.to_prompt() -> str`
- Renders `ACTIVE_TAGS: ...` header + per-layer `## name\n{content}` blocks

### `ContextAssembly.total_tokens` (property)
- Sum of all layer `token_count` values

## Invariants

- `MessageMeta.tags` always list of strings
- `Message.token_count` always >= 1 for non-empty content
- `importance` stored as float after construction
