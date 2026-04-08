# Module Analysis: app

Layer: 5
File: src/llmc/app.py
Status: analyzed

## Purpose

Central application orchestrator. Owns the REPL loop, single-shot `run_once()`, and all
slash command handlers. Wires together all subsystems: config, storage, context,
providers, tools, console, and subagents.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `LLMCApplication` | class | Top-level application object |
| `run_once(raw_input, json_mode)` | method | Single-prompt execution, returns dict payload |
| `repl()` | method | Interactive REPL loop; returns exit code |
| `_handle(raw_input, render_output)` | method | Dispatch: slash command OR LLM call |
| `_handle_command(name, args)` | method | Handles all `/command` inputs |
| `_expand_file_refs(text, refs)` | method | Inlines `@file` / `@dir` content into text |
| `_build_prompt(context, user_content)` | method | Assembles final prompt string |
| `_collect_preflight_tool_context(text)` | method | Pre-executes tools for obvious current-data requests |
| `config_snapshot()` | method | Returns serializable config dict |

## State

| Field | Type | Description |
|-------|------|-------------|
| `root_dir` | `Path` | Working directory |
| `config` | `AppConfig` | Loaded application config |
| `console` | `TerminalConsole` | Terminal renderer |
| `store` | `SessionStore` | JSONL session manager |
| `context_manager` | `ContextManager` | Context assembler |
| `current_model` | `str` | Active model name |
| `active_session` | `SessionHandle` | Current session reference |
| `current_role` | `str` | Active role name |
| `current_thinking_override` | `str | None` | Thinking level override |
| `tool_registry` | `ToolRegistry` | Registered built-in tools |

## Request Handling Flow

1. Parse input via `parse_user_input`
2. If slash command → `_handle_command` (no LLM call)
3. Else:
   a. Expand `@file` references
   b. Collect preflight tool context for weather/status keywords
   c. Assemble context via `ContextManager`
   d. Build prompt
   e. Resolve provider
   f. If no preflight traces: pass tools + executor to provider (tool-calling mode)
   g. Otherwise: skip tool passing (preflight already ran)
   h. Parse structured response
   i. Persist user + assistant messages
   j. Update context (markdown promotion)
   k. Render output if `render_output=True`

## Slash Commands

`/help, /exit, /model, /thinking, /models, /compact, /clear, /context, /shell, /web, /status, /delegate`

## Integration Points

- Instantiated by `cli.py`
- Orchestrates all other modules
