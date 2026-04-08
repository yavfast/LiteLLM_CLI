# Module Analysis: console

Layer: 2
File: src/llmc/console.py
Status: analyzed

## Purpose

Terminal rendering layer. Wraps `rich` library if available; falls back to plain `print`.
Handles all display concerns: headers, messages, context tables, help text, confirmation prompts.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `TerminalConsole` | class | Main rendering facade |
| `print_header(...)` | method | Shows model/session/token info in panel |
| `print_message(message)` | method | Renders message content + metadata |
| `print_info(text)` | method | Plain info print |
| `print_context(assembly)` | method | Shows context layers table |
| `confirm_action(prompt, ...)` | method | Interactive y/n/e/a prompt; returns `(approved, allow_all, edited_cmd)` |
| `print_config(data)` | method | Prints config dict |
| `print_help()` | method | Lists all slash commands |

## Contracts

### `confirm_action(prompt) -> tuple[bool, bool, str | None]`
- `y` → `(True, False, None)`
- `n` → `(False, False, None)`
- `a` → `(True, True, None)` — approve all future
- `e` → `(True, False, edited_str)` — user provides edited command

## Notes

- `rich` is optional: `Console`, `Markdown`, `Panel`, `Table` are set to `None` on ImportError
- All methods degrade gracefully to `print()` if rich is unavailable
