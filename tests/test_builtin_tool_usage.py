import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.app import LLMCApplication


class BuiltinToolUsageTests(unittest.TestCase):
    def test_mock_provider_uses_web_search_tool_for_fresh_info(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root, provider_override="mock")
                with patch.object(
                    app.tool_registry,
                    "execute",
                    return_value={"ok": True, "answer": "5-day weather forecast for Kyiv", "results": []},
                ) as execute_tool:
                    payload = app.run_once("What is the 5 day weather forecast in Kyiv?", json_mode=True)
        self.assertTrue(payload["tool_traces"])
        self.assertEqual(payload["tool_traces"][0]["tool"], "web_search_tavily")
        execute_tool.assert_called()

    def test_mock_provider_uses_system_status_tool_for_hardware_check(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root, provider_override="mock")
                with patch.object(
                    app.tool_registry,
                    "execute",
                    return_value={"ok": True, "cpu": {"count": 8}, "memory": {"used_pct": 42.0}, "storage": {"used_pct": 55.0}},
                ) as execute_tool:
                    payload = app.run_once("Check CPU, RAM and storage status", json_mode=True)
        self.assertTrue(payload["tool_traces"])
        self.assertEqual(payload["tool_traces"][0]["tool"], "system_status")
        execute_tool.assert_called()


if __name__ == "__main__":
    unittest.main()
