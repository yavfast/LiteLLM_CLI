# Module Analysis: tools

Layer: 3
File: src/llmc/tools.py
Status: analyzed

## Purpose

Built-in tool implementations and registry. Two tools: Tavily web search and system status.
Tools expose OpenAI-style schema and an `execute()` method for uniform invocation.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `ShellTool` | class | Runs shell commands via `subprocess.run` |
| `BuiltinTool` | Protocol | Interface: `name`, `schema()`, `execute(arguments)` |
| `TavilyWebSearchTool` | dataclass | Calls Tavily REST API for web search |
| `SystemStatusTool` | dataclass | Reads CPU, RAM, storage, OS info from local machine |
| `ToolRegistry` | class | Dict of name → tool; `default()` factory creates both tools |

## Tool Contracts

### `ShellTool.run(command: str) -> ShellResult`
- Runs with `shell=True`, captures stdout/stderr, timeout from config
- Output trimmed via `trim_lines()`

### `TavilyWebSearchTool.execute(args) -> dict`
- `api_key` absent → `{ok: false, error: "TAVILY_API_KEY is not configured"}`
- `max_results` clamped to `[1, 10]`
- Returns `{ok: true, query, topic, answer, results: [{title, url, content, score}]}`
- Network error → `{ok: false, error: str(exc), query, topic}`

### `SystemStatusTool.execute(args) -> dict`
- `scope`: `summary | cpu | memory | storage | full`
- Non-`full` scope returns only the requested slice
- Uses `shutil.disk_usage`, `/proc/meminfo` reader, `os.getloadavg`

### `ToolRegistry.execute(name, arguments) -> dict`
- Dispatches to registered tool by name
- Returns `{ok: false, error: "unknown tool: {name}"}` for unknown tools

## Helper Functions

- `_read_meminfo()` — reads `/proc/meminfo` on Linux; returns dict with `total_kb`, `available_kb`, etc.
- `_safe_loadavg()` — `os.getloadavg()` wrapped in try/except; returns `[]` on Windows

## Integration Points

- `ToolRegistry.default()` instantiated in `app.py`
- Tool schemas passed to provider via `tool_registry.schemas()`
- Tool execution via `tool_registry.execute(name, args)` in provider loop and app commands
