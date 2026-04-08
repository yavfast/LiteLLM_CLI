# Module Analysis: context

Layer: 3
File: src/llmc/context.py
Status: analyzed

## Purpose

Dynamic context assembly engine. Builds the four-layer prompt before each LLM request.
Also persists important assistant messages back into project/topic markdown files.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `ContextManager` | class | Assembles context, scores messages, manages markdown context files |
| `score_message(message, tags, now_ts)` | method | Returns `[0.0, 1.0]` relevance score |
| `assemble_context(messages, tags, model)` | method | Builds four-layer `ContextAssembly` |
| `update_contexts(message)` | method | Promotes high-importance messages to markdown files |

## Scoring Formula

```
score = 0.2 * freshness + 0.5 * tag_relevance + 0.3 * importance + context_boost
```

Where:
- `freshness = exp(-age_hours / 72.0)` — exponential decay over ~72 hours
- `tag_relevance = avg(per-tag scores from MessageMeta.tag_scores)` — 0.7 if tag present but not scored
- `importance = (message.meta.importance + 1.0) / 2.0` — normalized from `[-1, 1]` to `[0, 1]`
- `context_boost = 0.1` if `meta.context == "project:default"`

## Context Assembly

Four layers assembled in order:
1. `system_core` — role instructions + current date (5% of budget)
2. `project_state` — `_state.md` + `architecture.md` content (25%)
3. `topic_context` — scored/filtered historical messages and topic files (30%)
4. `active_window` — last N messages from session (40%)

Each layer truncated independently via `_truncate_to_budget()`.

## Context Promotion Rule

`update_contexts()` triggers when `message.meta.importance >= 0.5`:
- Appends summary entry to `contexts/projects/default/_state.md`
- For each tag matching `#word` pattern (no `:` in tag): appends to `contexts/topics/{word}.md`

## Integration Points

- Used exclusively by `app.py`
- Reads from `contexts/projects/default/` and `contexts/topics/`
- Reads role files from `roles/`
