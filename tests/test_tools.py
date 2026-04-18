import io
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.tools import CurrentDateTimeTool, ShellExecuteTool, SystemStatusTool, TavilyWebSearchTool, ToolRegistry


class ToolsTests(unittest.TestCase):
    def test_tavily_tool_requires_api_key(self) -> None:
        tool = TavilyWebSearchTool(api_key=None)
        result = tool.execute({"query": "weather in Kyiv"})
        self.assertFalse(result["ok"])
        self.assertIn("TAVILY_API_KEY", result["error"])

    def test_tavily_tool_parses_response(self) -> None:
        tool = TavilyWebSearchTool(api_key="test-key")
        fake_payload = {
            "answer": "Kyiv weather will be mild.",
            "results": [
                {
                    "title": "Forecast",
                    "url": "https://example.com/weather",
                    "content": "5 day forecast",
                    "score": 0.95,
                }
            ],
        }
        with patch("llmc.tools.web_search_tavily.urlopen") as mocked_urlopen:
            mocked_urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(fake_payload).encode("utf-8")
            result = tool.execute({"query": "weather in Kyiv", "max_results": 3})
        self.assertTrue(result["ok"])
        self.assertEqual(result["answer"], "Kyiv weather will be mild.")
        self.assertEqual(result["results"][0]["title"], "Forecast")

    def test_tavily_tool_default_max_results_is_one(self) -> None:
        # [R_ARCH_07] — default must be 1 to preserve context budget.
        tool = TavilyWebSearchTool(api_key="test-key")
        schema = tool.schema()
        self.assertEqual(
            schema["function"]["parameters"]["properties"]["max_results"]["default"],
            1,
        )

    def test_tavily_tool_applies_default_when_max_results_missing(self) -> None:
        # Missing max_results falls back to 1, not the old 5.
        tool = TavilyWebSearchTool(api_key="test-key")
        captured_payload: dict[str, object] = {}
        fake_payload = {"answer": "x", "results": []}

        def _capture(request: object, **_: object) -> object:
            import json as _json
            data = getattr(request, "data", None)
            if data is not None:
                captured_payload.update(_json.loads(data.decode("utf-8")))

            class _FakeCM:
                def __enter__(self_inner):  # type: ignore[no-untyped-def]
                    class _Resp:
                        def read(self):  # type: ignore[no-untyped-def]
                            return _json.dumps(fake_payload).encode("utf-8")
                    return _Resp()

                def __exit__(self_inner, *a):  # type: ignore[no-untyped-def]
                    return False
            return _FakeCM()

        with patch("llmc.tools.web_search_tavily.urlopen", side_effect=_capture):
            tool.execute({"query": "weather"})
        self.assertEqual(captured_payload.get("max_results"), 1)

    def test_system_status_tool_returns_core_metrics(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            result = SystemStatusTool(root_dir=Path(tmp_dir)).execute({"scope": "full"})
        self.assertTrue(result["ok"])
        self.assertIn("cpu", result)
        self.assertIn("memory", result)
        self.assertIn("storage", result)

    def test_tool_registry_contains_builtin_tools(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            registry = ToolRegistry.default(Path(tmp_dir))
        self.assertIn("web_search_tavily", registry.names())
        self.assertIn("system_status", registry.names())
        self.assertIn("shell_execute", registry.names())
        self.assertIn("current_datetime", registry.names())

    def test_shell_execute_tool_runs_echo(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            tool = ShellExecuteTool(cwd=Path(tmp_dir))
            result = tool.execute({"command": "echo hello"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["exit_code"], 0)
        self.assertIn("hello", result["stdout"])

    def test_shell_execute_tool_returns_error_on_failure(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            tool = ShellExecuteTool(cwd=Path(tmp_dir))
            result = tool.execute({"command": "false"})
        self.assertFalse(result["ok"])
        self.assertNotEqual(result["exit_code"], 0)

    def test_shell_execute_tool_rejects_empty_command(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            tool = ShellExecuteTool(cwd=Path(tmp_dir))
            result = tool.execute({"command": ""})
        self.assertFalse(result["ok"])
        self.assertIn("error", result)

    def test_shell_execute_tool_schema(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            tool = ShellExecuteTool(cwd=Path(tmp_dir))
        schema = tool.schema()
        self.assertEqual(schema["function"]["name"], "shell_execute")
        self.assertIn("command", schema["function"]["parameters"]["properties"])

    def test_current_datetime_tool_returns_datetime(self) -> None:
        tool = CurrentDateTimeTool()
        result = tool.execute({})
        self.assertTrue(result["ok"])
        self.assertIn("date", result)
        self.assertIn("time", result)
        self.assertIn("weekday", result)

    def test_current_datetime_tool_schema(self) -> None:
        tool = CurrentDateTimeTool()
        schema = tool.schema()
        self.assertEqual(schema["function"]["name"], "current_datetime")


if __name__ == "__main__":
    unittest.main()