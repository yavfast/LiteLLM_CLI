# Module Analysis: providers

Layer: 3
File: src/llmc/providers.py
Status: analyzed

## Purpose

LLM provider abstraction layer. Defines the `LLMProvider` Protocol, implements:
- `MockProvider` — deterministic in-test fallback with heuristic tool execution
- `LiteLLMRuntimeProvider` — actual LLM calls via `litellm` library with tool-calling loop
- `OllamaModelProvider` — Ollama REST API for model listing only

Also contains response parsing (`parse_structured_response`) and model utilities.

## Entities

| Name | Type | Description |
|------|------|-------------|
| `LLMProvider` | Protocol | `complete(prompt, model, tools, tool_executor, thinking)` + `list_models()` |
| `MockProvider` | dataclass | Returns scripted responses; executes real tools if executor provided |
| `LiteLLMRuntimeProvider` | dataclass | `litellm.completion()` call with 4-round tool-calling loop |
| `OllamaModelProvider` | dataclass | Lists Ollama models from REST API |
| `resolve_provider(config, model)` | function | Returns Mock if `LLMC_PROVIDER=mock` or model starts with `mock/`; else LiteLLM |
| `list_available_models(config, model)` | function | Mock + Ollama models; prepends current model if absent |
| `normalize_model_name(model)` | function | `github-copilot/` → `github_copilot/` normalization |
| `parse_structured_response(raw, text, refs)` | function | Parses LLM JSON response; synthesizes fallback on failure |
| `summarize_text(text, fallback)` | function | Strips whitespace, truncates to 160 chars |

## Provider Contracts

### `LiteLLMRuntimeProvider.complete()`
- Tool-calling loop: up to 4 rounds
- Per round: if response has tool_calls → executes each tool → appends tool result → continues
- Returns `ProviderResult` with accumulated `tool_traces`
- If loop exhausted: returns `"Tool-calling loop exceeded max rounds"`
- `reasoning_effort` passed unless thinking == `"default"`

### `MockProvider.complete()`
- Checks message for keywords: weather/forecast/news → `web_search_tavily`; cpu/ram/storage → `system_status`
- Executes real tool_executor if provided and keywords match
- Returns structured JSON response matching expected LLM response contract

### `parse_structured_response(raw, user_text, file_refs) -> StructuredLLMResponse`
- Strips ` ```json ` code fence if present
- On parse success: extracts `user_meta`, `assistant_meta`, `response`
- On `JSONDecodeError`: synthesizes metadata from `infer_tags` and `summarize_text`

## Integration Points

- Used by `app.py` via `resolve_provider()` and `list_available_models()`
- `infer_tags` imported from `parser.py` for fallback metadata synthesis
