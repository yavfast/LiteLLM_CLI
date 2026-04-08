# Module Analysis: utils

Layer: 0
File: src/llmc/utils.py
Status: analyzed

## Purpose

Pure utility functions with no project-level dependencies. Used across all layers as a foundation.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `now_utc()` | function | Returns current UTC time as ISO 8601 string |
| `token_count(text)` | function | Approximates token count as `ceil(len(text) / 4)` |
| `slugify(value)` | function | Converts arbitrary string to URL-safe slug |
| `ensure_dir(path)` | function | `mkdir -p` wrapper; returns the path |
| `dedupe_preserve_order(items)` | function | Deduplicates iterable while preserving insertion order |
| `trim_lines(text, max_lines)` | function | Truncates text to max_lines, with a summary header |

## Contracts

### `token_count(text: str) -> int`
- Input: any string
- Output: `max(1, ceil(len(text) / 4))` — minimum 1, 0 for empty string
- No external calls; pure computation

### `slugify(value: str) -> str`
- Strips, lowercases, replaces non-alphanumeric runs with `-`
- Returns `"default"` for all-punctuation inputs

### `trim_lines(text: str, max_lines: int) -> str`
- If `len(lines) <= max_lines`: returns unchanged
- Otherwise: returns last `min(5, max_lines)` lines with prefix `[LOGS: N lines, showing last M]`

## Notes

- All functions are stateless and side-effect free except `ensure_dir`
- `token_count` is an approximation only (not a real tokenizer)
