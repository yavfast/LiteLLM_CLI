# GitHub Copilot Provider Verification

- Date: 2026-03-30
- LiteLLM version: 1.74.0
- Status: code paths verified, unit tests added

## Scope

Full code-level verification of GitHub Copilot LLM provider support in llmc.

## Verified Code Paths

### 1. Model name normalization
- `normalize_model_name("github-copilot/X")` -> `"github_copilot/X"` (hyphen to underscore)
- Only the provider prefix is converted; model name hyphens are preserved
- Other providers are unaffected

### 2. Thinking resolution
- `resolve_model_thinking()` checks both `github_copilot/` and `github-copilot/` forms
- Config overrides work regardless of which form the user or config uses
- Default thinking (`"none"`) works correctly for copilot models

### 3. Provider resolution
- `resolve_provider()` returns `LiteLLMRuntimeProvider` for `github_copilot/` models
- Copilot models are not mistakenly routed to `MockProvider`

### 4. LiteLLM completion flow
- Model name `github_copilot/X` is passed correctly to `litellm.completion()`
- Tool-calling loop works (tested with mocked tool calls)
- `reasoning_effort` is omitted when thinking is `"default"`
- `reasoning_effort="none"` is passed when thinking is `"none"` (project convention)

### 5. Application integration
- `LLMCApplication.__init__` normalizes copilot model from config
- `/model github-copilot/X` command normalizes to `github_copilot/X`

## LiteLLM 1.74.0 Copilot Support

LiteLLM provides:
- OAuth Device Flow authentication (no API keys needed)
- Token storage in `~/.config/litellm/github_copilot/` (configurable via `GITHUB_COPILOT_TOKEN_DIR`)
- 31 supported models including GPT-5 family, Claude 4 family, Gemini
- Vision support, extended thinking, responses API
- System message conversion (system -> assistant) enabled by default

## Test Coverage Added

New test file: `tests/test_github_copilot.py` (15 tests)

| Test class | Count | Coverage |
|-----------|-------|---------|
| CopilotModelNameTests | 4 | normalize_model_name with all variants |
| CopilotThinkingResolutionTests | 4 | resolve_model_thinking with both name forms |
| CopilotProviderResolutionTests | 2 | resolve_provider returns correct type |
| CopilotProviderCompleteFlowTests | 3 | complete() model, tools, thinking |
| CopilotAppIntegrationTests | 2 | app init and /model command |

## Remaining External Blocker

Live end-to-end verification requires a valid GitHub Copilot subscription and OAuth device flow
authorization. The `tests/live_integration_flows.py::test_github_copilot_weather_kyiv` test
covers this path but requires `GITHUB_COPILOT_TOKEN` and `LLMC_RUN_LIVE_TESTS=1`.

## Conclusion

All project-side code paths for GitHub Copilot are correct and now have unit test coverage.
No code changes were needed — the integration was already properly implemented.
