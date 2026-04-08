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
        with patch("llmc.tools.urlopen") as mocked_urlopen:
            mocked_urlopen.return_value.__enter__.return_value.read.return_value = json.dumps(fake_payload).encode("utf-8")
            result = tool.execute({"query": "weather in Kyiv", "max_results": 3})
        self.assertTrue(result["ok"])
        self.assertEqual(result["answer"], "Kyiv weather will be mild.")
        self.assertEqual(result["results"][0]["title"], "Forecast")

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