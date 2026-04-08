import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.app import LLMCApplication
from llmc.cli import build_parser
from llmc.models import ProviderResult


def _fake_provider():
    return type(
        "FakeProvider",
        (),
        {
            "complete": lambda self, prompt, model, tools=None, tool_executor=None, thinking=None: ProviderResult(
                content='{"user_meta": {}, "assistant_meta": {}, "response": "ok"}',
                model=model,
                thinking=thinking or "none",
            )
        },
    )()


class CLIParserTests(unittest.TestCase):
    def test_run_command_parses_prompt(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["run", "hello world", "--json"])
        self.assertEqual(args.prompt, "hello world")
        self.assertTrue(args.json)

    def test_run_command_accepts_model_flag(self) -> None:
        parser = build_parser()
        args = parser.parse_args(["run", "hello", "--model", "ollama/qwen3:8b", "--json"])
        self.assertEqual(args.model, "ollama/qwen3:8b")


class CLIRunTests(unittest.TestCase):
    def test_run_once_returns_response(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root)
            with patch("llmc.app.resolve_provider", return_value=_fake_provider()):
                payload = app.run_once("hello world", json_mode=True)
        self.assertIn("response", payload)

    def test_run_once_with_model_override(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root)
            app.current_model = "ollama/qwen3:8b"
            with patch("llmc.app.resolve_provider", return_value=_fake_provider()):
                payload = app.run_once("hello weather", json_mode=True)
        self.assertEqual(payload["model"], "ollama/qwen3:8b")


if __name__ == "__main__":
    unittest.main()
