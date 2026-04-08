# Error Handling

## [R_ERR_01] Built-in tools return structured error dicts, never raise
Severity: **must**

All `BuiltinTool.execute()` implementations catch exceptions and return a dict with `ok: False`
rather than propagating exceptions to callers.

Example from `src/llmc/tools.py`:
```python
def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
    if not self.api_key:
        return {"ok": False, "error": "TAVILY_API_KEY is not configured", ...}
    try:
        with urlopen(request, timeout=self.timeout) as response:
            result = json.loads(response.read())
    except Exception as exc:
        return {"ok": False, "error": str(exc), "query": query, "topic": topic}
    ...
    return {"ok": True, ...}
```

## [R_ERR_02] LLM response parse failures produce fallback metadata
Severity: **must**

`parse_structured_response()` in `providers.py` catches `json.JSONDecodeError` and synthesizes
metadata from `infer_tags()` and `summarize_text()` instead of raising.

Example from `src/llmc/providers.py`:
```python
try:
    data = json.loads(payload)
    ...
    return StructuredLLMResponse(...)
except json.JSONDecodeError:
    user_tags = infer_tags(user_text, file_refs)
    return StructuredLLMResponse(response=raw, ...)
```

## [R_ERR_03] Missing config file is silent
Severity: **must**

`load_config()` returns defaults when the config file is absent or path is None.
No warning or exception is raised.

Reference: `src/llmc/config.py`

## [R_ERR_04] ToolRegistry returns error dict for unknown tools
Severity: **must**

Rather than raising `KeyError`, `ToolRegistry.execute()` returns `{ok: false, error: "unknown tool: {name}"}`.

Reference: `src/llmc/tools.py`

## [R_ERR_05] Subagent failures return error strings
Severity: **should**

`spawn_subagent()` wraps non-zero exit codes and JSON parse failures in human-readable
error strings, which bubble back as assistant messages rather than exceptions.

Reference: `src/llmc/subagents.py`

## [R_ERR_06] Shell command output is always captured and truncated
Severity: **must**

`ShellTool.run()` always uses `capture_output=True, check=False`. Exit code is returned
in `ShellResult` but never raised as an exception. Output is trimmed via `trim_lines()`.

Reference: `src/llmc/tools.py`
