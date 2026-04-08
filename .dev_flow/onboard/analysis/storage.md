# Module Analysis: storage

Layer: 2
File: src/llmc/storage.py
Status: analyzed

## Purpose

JSONL-based session store. Manages session files, message appending, loading, rewriting,
and compaction (summarization of old messages while preserving pinned and recent ones).

## Entities

| Name | Type | Description |
|------|------|-------------|
| `SessionStore` | class | Manages a directory of `*.jsonl` session files |
| `create_session(session_id)` | method | Creates new `.jsonl` file and returns handle |
| `get_or_create_active_session(session_id)` | method | Returns latest existing or creates new session |
| `append(handle, message)` | method | Appends one message as JSON line |
| `load_messages(handle)` | method | Reads all messages from JSONL file |
| `rewrite(handle, messages)` | method | Overwrites file with provided message list |
| `compact(handle, keep_last_n)` | method | Summarizes old messages, preserves pinned + last N |

## Contracts

### `get_or_create_active_session(session_id) -> SessionHandle`
- If file `{session_id}.jsonl` exists: returns it
- Else if any `*.jsonl` files exist: returns alphabetically latest
- Else: creates new session

### `compact(handle, keep_last_n=4) -> list[Message]`
- If total messages ≤ keep_last_n: returns messages unchanged
- Pinned messages always preserved in full
- Non-pinned old messages replaced with summary-only copies using `meta.summary` or first 160 chars of content
- Result is `preserved_pinned + summarized_old + last_n`; written back via `rewrite()`

## Error Handling

- Missing JSONL file: returns empty list (no error)
- Malformed JSON lines: would raise `json.JSONDecodeError` — not caught (let tests surface)

## Integration Points

- Used exclusively by `app.py`
