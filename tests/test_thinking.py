import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.app import LLMCApplication
from llmc.config import AppConfig, resolve_model_thinking
from llmc.models import ProviderResult


class ThinkingConfigTests(unittest.TestCase):
    def test_default_thinking_is_disabled(self) -> None:
        config = AppConfig()
        self.assertEqual(resolve_model_thinking(config, "ollama/qwen3.5:9b"), "none")

    def test_model_override_takes_precedence(self) -> None:
        config = AppConfig()
        config.models.overrides["ollama/qwen3.5:9b"] = {"thinking": "low"}
        self.assertEqual(resolve_model_thinking(config, "ollama/qwen3.5:9b"), "low")

    def test_application_passes_disabled_thinking_by_default(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root, provider_override="mock")
            fake_provider = type(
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
            with patch("llmc.app.resolve_provider", return_value=fake_provider):
                payload = app.run_once("hello", json_mode=True)
        self.assertEqual(payload["thinking"], "none")

    def test_cli_override_changes_thinking_level(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root, provider_override="mock")
            app.current_thinking_override = "low"
            fake_provider = type(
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
            with patch("llmc.app.resolve_provider", return_value=fake_provider):
                payload = app.run_once("hello", json_mode=True)
        self.assertEqual(payload["thinking"], "low")


if __name__ == "__main__":
    unittest.main()
