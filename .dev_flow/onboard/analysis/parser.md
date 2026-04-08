# Module Analysis: parser

Layer: 2
File: src/llmc/parser.py
Status: analyzed

## Purpose

Tokenizes raw user input into structured `ParsedInput`. Infers semantic tags from
text content, hashtags, file extensions, and keywords.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `parse_user_input(raw)` | function | Returns `ParsedInput` — splits slash commands, file refs, text |
| `infer_tags(text, file_refs)` | function | Derives tag list from content heuristics |
| `FILE_REF_PATTERN` | regex | Matches `@path` tokens in text |
| `HASHTAG_PATTERN` | regex | Matches `#tag` tokens in text |
| `EXTENSION_TAGS` | dict | Maps file extensions to tag lists |
| `KEYWORD_TAGS` | dict | Maps lowercase keywords to tags |

## Contracts

### `parse_user_input(raw: str) -> ParsedInput`
- Input starting with `/` → `is_slash_command=True`, tokenized with `shlex`
- `@ref` tokens extracted as `file_refs`, removed from text
- Remaining text preserved as `text`

### `infer_tags(text: str, file_refs: list[str] | None) -> list[str]`
- Returns `["#general"]` if no other tags found
- Deduplication order preserved via `dedupe_preserve_order`
- Extension → tag mappings: `.py` → `#code, #python`; `.md` → `#docs`; etc.
- Keyword matches on lowercased text: `"bug"/"error"` → `#bug`, `"refactor"` → `#refactor`, etc.
- File names produce `#file:{name.lower()}` tags

## Integration Points

- Used by `providers.py` (`infer_tags` for response metadata)
- Used by `app.py` (`parse_user_input`, `infer_tags`)
