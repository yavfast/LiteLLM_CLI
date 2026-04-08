# Testing Patterns

## [R_TEST_01] Test file per module
Severity: **should**

Each source module has a corresponding `tests/test_{module}.py` file.

| Source | Test |
|--------|------|
| `models.py` | `test_models.py` |
| `parser.py` | `test_parser.py` |
| `storage.py` | `test_storage.py` |
| `context.py` | `test_context.py` |
| `tools.py` | `test_tools.py` |
| `providers.py` | `test_provider_tools.py` |
| `cli.py` + `app.py` | `test_cli.py` |
| `thinking logic` | `test_thinking.py` |

## [R_TEST_02] Mock provider for unit tests
Severity: **must**

Unit tests MUST use `--provider mock` or instantiate `MockProvider` directly.
No real LLM API calls in test_*.py files.

Live/integration tests are isolated in `live_integration_flows.py` and NOT run as part
of the regular `pytest` suite.

## [R_TEST_03] pytest as the test runner
Severity: **must**

All tests follow pytest conventions (functions starting with `test_`, plain `assert` statements).
No `unittest.TestCase` unless there is a specific reason.

## [R_TEST_04] Test coverage for all error paths
Severity: **should**

Each tool and provider error path (missing API key, network error, bad JSON) should
have a corresponding test case.

Example from `test_tools.py`:
```python
def test_tavily_no_api_key():
    tool = TavilyWebSearchTool(api_key=None)
    result = tool.execute({"query": "test"})
    assert result["ok"] is False
    assert "TAVILY_API_KEY" in result["error"]
```

## [R_TEST_05] Fixture-based temporary directories
Severity: **should**

Tests using file I/O (storage, context, roles) should use `tmp_path` fixture to avoid
polluting the project directory.

## Running Tests

```bash
pytest tests/
```

Live flows (manual only, not in CI):
```bash
python tests/live_integration_flows.py
```
