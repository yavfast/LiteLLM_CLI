"""Unit tests for GitHub Copilot LLM provider support.

Covers model name normalization, thinking resolution, provider resolution,
and the complete() flow with a mocked litellm.completion for github_copilot/ models.
"""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.config import AppConfig, resolve_model_thinking
from llmc.providers import (
    LiteLLMRuntimeProvider,
    _setup_copilot_token_dir,
    normalize_model_name,
    resolve_provider,
)


class CopilotModelNameTests(unittest.TestCase):
    """normalize_model_name converts github-copilot/ (hyphen) to github_copilot/ (underscore)."""

    def test_hyphen_to_underscore(self) -> None:
        self.assertEqual(normalize_model_name("github-copilot/gpt-5-mini"), "github_copilot/gpt-5-mini")

    def test_underscore_unchanged(self) -> None:
        self.assertEqual(normalize_model_name("github_copilot/gpt-5-mini"), "github_copilot/gpt-5-mini")

    def test_other_providers_unchanged(self) -> None:
        self.assertEqual(normalize_model_name("ollama/qwen3.5:9b"), "ollama/qwen3.5:9b")
        self.assertEqual(normalize_model_name("openai/gpt-4o"), "openai/gpt-4o")

    def test_hyphen_only_first_occurrence(self) -> None:
        result = normalize_model_name("github-copilot/claude-sonnet-4")
        self.assertEqual(result, "github_copilot/claude-sonnet-4")


class CopilotThinkingResolutionTests(unittest.TestCase):
    """resolve_model_thinking checks both hyphen and underscore forms of copilot model names."""

    def test_default_thinking_for_copilot_model(self) -> None:
        config = AppConfig()
        self.assertEqual(resolve_model_thinking(config, "github_copilot/gpt-5-mini"), "none")

    def test_override_with_underscore_form(self) -> None:
        config = AppConfig()
        config.models.overrides["github_copilot/gpt-5-mini"] = {"thinking": "low"}
        self.assertEqual(resolve_model_thinking(config, "github_copilot/gpt-5-mini"), "low")

    def test_override_with_hyphen_form_matches_underscore_query(self) -> None:
        config = AppConfig()
        config.models.overrides["github-copilot/gpt-5-mini"] = {"thinking": "medium"}
        self.assertEqual(resolve_model_thinking(config, "github_copilot/gpt-5-mini"), "medium")

    def test_override_with_underscore_form_matches_hyphen_query(self) -> None:
        config = AppConfig()
        config.models.overrides["github_copilot/gpt-5-mini"] = {"thinking": "high"}
        self.assertEqual(resolve_model_thinking(config, "github-copilot/gpt-5-mini"), "high")


class CopilotProviderResolutionTests(unittest.TestCase):
    """resolve_provider returns LiteLLMRuntimeProvider for github_copilot/ models."""

    def test_copilot_model_uses_litellm_provider(self) -> None:
        config = AppConfig()
        provider = resolve_provider(config, "github_copilot/gpt-5-mini")
        self.assertIsInstance(provider, LiteLLMRuntimeProvider)

    def test_copilot_model_not_treated_as_mock(self) -> None:
        from llmc.providers import MockProvider

        config = AppConfig()
        provider = resolve_provider(config, "github_copilot/gpt-5-mini")
        self.assertNotIsInstance(provider, MockProvider)


class CopilotProviderCompleteFlowTests(unittest.TestCase):
    """LiteLLMRuntimeProvider.complete() works with github_copilot/ models (mocked)."""

    def test_copilot_model_passes_correct_model_to_litellm(self) -> None:
        calls: list[dict] = []

        def fake_completion(**kwargs):
            calls.append(kwargs)
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"user_meta": {}, "assistant_meta": {}, "response": "copilot answer"}',
                            "tool_calls": [],
                        }
                    }
                ]
            }

        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            result = provider.complete(
                prompt="INSTRUCTIONS:\nReturn JSON\n\nUSER_MESSAGE:\nhello",
                model="github_copilot/gpt-5-mini",
                thinking="none",
            )

        self.assertEqual(calls[0]["model"], "github_copilot/gpt-5-mini")
        self.assertIn("copilot answer", result.content)
        self.assertEqual(result.model, "github_copilot/gpt-5-mini")

    def test_copilot_model_with_tool_calling(self) -> None:
        calls: list[dict] = []

        def fake_completion(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                return {
                    "choices": [
                        {
                            "message": {
                                "content": "",
                                "tool_calls": [
                                    {
                                        "id": "call-copilot-1",
                                        "type": "function",
                                        "function": {
                                            "name": "web_search_tavily",
                                            "arguments": '{"query":"test query","max_results":3}',
                                        },
                                    }
                                ],
                            }
                        }
                    ]
                }
            return {
                "choices": [
                    {
                        "message": {
                            "content": '{"user_meta": {}, "assistant_meta": {}, "response": "tool result"}',
                            "tool_calls": [],
                        }
                    }
                ]
            }

        executed: list[tuple[str, dict]] = []

        def tool_executor(name: str, arguments: dict) -> dict:
            executed.append((name, arguments))
            return {"ok": True, "answer": "search result"}

        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            result = provider.complete(
                prompt="INSTRUCTIONS:\nReturn JSON\n\nUSER_MESSAGE:\nsearch something",
                model="github_copilot/gpt-5-mini",
                tools=[{"type": "function", "function": {"name": "web_search_tavily"}}],
                tool_executor=tool_executor,
                thinking="none",
            )

        self.assertEqual(len(executed), 1)
        self.assertEqual(executed[0][0], "web_search_tavily")
        self.assertEqual(result.tool_traces[0]["tool"], "web_search_tavily")
        self.assertIn("tool result", result.content)

    def test_copilot_model_with_default_thinking_skips_reasoning_effort(self) -> None:
        calls: list[dict] = []

        def fake_completion(**kwargs):
            calls.append(kwargs)
            return {
                "choices": [
                    {
                        "message": {
                            "content": "ok",
                            "tool_calls": [],
                        }
                    }
                ]
            }

        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            provider.complete(
                prompt="USER_MESSAGE:\nhello",
                model="github_copilot/gpt-5-mini",
                thinking="default",
            )

        self.assertNotIn("reasoning_effort", calls[0])


class CopilotConfigTests(unittest.TestCase):
    """Default config includes github_copilot provider with token_dir."""

    def test_default_config_has_github_copilot_provider(self) -> None:
        config = AppConfig()
        self.assertIn("github_copilot", config.providers)

    def test_default_token_dir_under_llmc_config(self) -> None:
        config = AppConfig()
        token_dir = config.providers["github_copilot"]["token_dir"]
        self.assertIn(".config", token_dir)
        self.assertIn("llmc", token_dir)
        self.assertIn("github_copilot", token_dir)

    def test_setup_copilot_token_dir_sets_env(self) -> None:
        config = AppConfig()
        config.providers["github_copilot"] = {"token_dir": "/tmp/test-copilot-tokens"}
        env_key = "GITHUB_COPILOT_TOKEN_DIR"
        old_value = os.environ.pop(env_key, None)
        try:
            _setup_copilot_token_dir(config)
            self.assertEqual(os.environ.get(env_key), "/tmp/test-copilot-tokens")
        finally:
            if old_value is not None:
                os.environ[env_key] = old_value
            else:
                os.environ.pop(env_key, None)

    def test_setup_copilot_token_dir_does_not_overwrite_existing_env(self) -> None:
        config = AppConfig()
        config.providers["github_copilot"] = {"token_dir": "/tmp/new-dir"}
        env_key = "GITHUB_COPILOT_TOKEN_DIR"
        old_value = os.environ.get(env_key)
        try:
            os.environ[env_key] = "/tmp/existing-dir"
            _setup_copilot_token_dir(config)
            self.assertEqual(os.environ[env_key], "/tmp/existing-dir")
        finally:
            if old_value is not None:
                os.environ[env_key] = old_value
            else:
                os.environ.pop(env_key, None)

    def test_config_yaml_overrides_token_dir(self) -> None:
        from llmc.config import load_config

        with TemporaryDirectory() as tmp_dir:
            config_path = Path(tmp_dir) / "config.yaml"
            config_path.write_text(
                "providers:\n  github_copilot:\n    token_dir: /custom/token/path\n",
                encoding="utf-8",
            )
            config = load_config(config_path)
            self.assertEqual(config.providers["github_copilot"]["token_dir"], "/custom/token/path")


class CopilotAppIntegrationTests(unittest.TestCase):
    """Application-level tests for copilot model flow."""

    def test_app_normalizes_copilot_model_on_init(self) -> None:
        from llmc.app import LLMCApplication

        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            config_path = root / "config.yaml"
            config_path.write_text(
                "general:\n  default_model: github-copilot/gpt-5-mini\n",
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root, config_path=config_path)
            self.assertEqual(app.current_model, "github_copilot/gpt-5-mini")

    def test_app_model_command_normalizes_copilot(self) -> None:
        from llmc.app import LLMCApplication

        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "sessions").mkdir()
            (root / "roles").mkdir()
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            with patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)}):
                app = LLMCApplication(root_dir=root, provider_override="mock")
                outcome = app._handle_command("model", ["github-copilot/claude-sonnet-4"])
            self.assertEqual(app.current_model, "github_copilot/claude-sonnet-4")
            self.assertIn("github_copilot/claude-sonnet-4", outcome.message)


if __name__ == "__main__":
    unittest.main()
