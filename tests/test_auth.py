"""Unit tests for provider authentication and interactive model selection."""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.auth import (
    PROVIDERS,
    ProviderInfo,
    apply_stored_credentials,
    authenticate_api_key,
    current_provider_name,
    is_authenticated,
    list_provider_models,
    load_stored_key,
    provider_for_model,
    save_api_key,
)


class ProviderRegistryTests(unittest.TestCase):
    def test_providers_list_not_empty(self) -> None:
        self.assertGreater(len(PROVIDERS), 0)

    def test_all_providers_have_unique_names(self) -> None:
        names = [p.name for p in PROVIDERS]
        self.assertEqual(len(names), len(set(names)))

    def test_provider_for_model_ollama(self) -> None:
        p = provider_for_model("ollama/qwen3.5:9b")
        self.assertIsNotNone(p)
        self.assertEqual(p.name, "ollama")

    def test_provider_for_model_copilot(self) -> None:
        p = provider_for_model("github_copilot/gpt-5-mini")
        self.assertIsNotNone(p)
        self.assertEqual(p.name, "github_copilot")

    def test_provider_for_model_openai(self) -> None:
        p = provider_for_model("openai/gpt-4o")
        self.assertIsNotNone(p)
        self.assertEqual(p.name, "openai")

    def test_provider_for_unknown_model(self) -> None:
        p = provider_for_model("some_unknown/model")
        self.assertIsNone(p)

    def test_current_provider_name(self) -> None:
        self.assertEqual(current_provider_name("ollama/qwen3.5:9b"), "ollama")
        self.assertEqual(current_provider_name("github_copilot/gpt-5-mini"), "github_copilot")
        self.assertEqual(current_provider_name("openai/gpt-4o"), "openai")


class CredentialStorageTests(unittest.TestCase):
    def test_save_and_load_api_key(self) -> None:
        with TemporaryDirectory() as tmp:
            provider = ProviderInfo(name="test", prefix="test/", auth_type="api_key", key_file="test.key")
            with patch("llmc.auth.CREDENTIALS_DIR", Path(tmp)):
                save_api_key(provider, "sk-test-123")
                loaded = load_stored_key(provider)
            self.assertEqual(loaded, "sk-test-123")

    def test_load_missing_key_returns_empty(self) -> None:
        with TemporaryDirectory() as tmp:
            provider = ProviderInfo(name="test", prefix="test/", auth_type="api_key", key_file="missing.key")
            with patch("llmc.auth.CREDENTIALS_DIR", Path(tmp)):
                loaded = load_stored_key(provider)
            self.assertEqual(loaded, "")

    def test_apply_stored_credentials_sets_env(self) -> None:
        with TemporaryDirectory() as tmp:
            cred_dir = Path(tmp)
            (cred_dir / "openai.key").write_text("sk-from-file", encoding="utf-8")
            old_val = os.environ.pop("OPENAI_API_KEY", None)
            try:
                with patch("llmc.auth.CREDENTIALS_DIR", cred_dir):
                    apply_stored_credentials()
                self.assertEqual(os.environ.get("OPENAI_API_KEY"), "sk-from-file")
            finally:
                if old_val is not None:
                    os.environ["OPENAI_API_KEY"] = old_val
                else:
                    os.environ.pop("OPENAI_API_KEY", None)

    def test_authenticate_api_key_stores_and_sets_env(self) -> None:
        with TemporaryDirectory() as tmp:
            provider = ProviderInfo(name="openai", prefix="openai/", auth_type="api_key",
                                    env_key="OPENAI_API_KEY", key_file="openai.key")
            old_val = os.environ.pop("OPENAI_API_KEY", None)
            try:
                with patch("llmc.auth.CREDENTIALS_DIR", Path(tmp)):
                    authenticate_api_key(provider, "sk-new-key")
                self.assertEqual(os.environ.get("OPENAI_API_KEY"), "sk-new-key")
                with patch("llmc.auth.CREDENTIALS_DIR", Path(tmp)):
                    self.assertEqual(load_stored_key(provider), "sk-new-key")
            finally:
                if old_val is not None:
                    os.environ["OPENAI_API_KEY"] = old_val
                else:
                    os.environ.pop("OPENAI_API_KEY", None)


class AuthCheckTests(unittest.TestCase):
    def test_ollama_always_authenticated(self) -> None:
        ollama = next(p for p in PROVIDERS if p.name == "ollama")
        self.assertTrue(is_authenticated(ollama))

    def test_openai_not_authenticated_without_key(self) -> None:
        openai_p = next(p for p in PROVIDERS if p.name == "openai")
        old_val = os.environ.pop("OPENAI_API_KEY", None)
        try:
            with patch("llmc.auth.CREDENTIALS_DIR", Path("/nonexistent/path")):
                self.assertFalse(is_authenticated(openai_p))
        finally:
            if old_val is not None:
                os.environ["OPENAI_API_KEY"] = old_val

    def test_openai_authenticated_with_env_key(self) -> None:
        openai_p = next(p for p in PROVIDERS if p.name == "openai")
        old_val = os.environ.get("OPENAI_API_KEY")
        try:
            os.environ["OPENAI_API_KEY"] = "sk-test"
            self.assertTrue(is_authenticated(openai_p))
        finally:
            if old_val is not None:
                os.environ["OPENAI_API_KEY"] = old_val
            else:
                os.environ.pop("OPENAI_API_KEY", None)


class ModelListingTests(unittest.TestCase):
    def test_openai_models_not_empty(self) -> None:
        openai_p = next(p for p in PROVIDERS if p.name == "openai")
        models = list_provider_models(openai_p)
        self.assertGreater(len(models), 0)

    def test_copilot_models_not_empty(self) -> None:
        copilot_p = next(p for p in PROVIDERS if p.name == "github_copilot")
        models = list_provider_models(copilot_p)
        self.assertGreater(len(models), 0)
        self.assertIn("gpt-5-mini", models)

    def test_anthropic_models_not_empty(self) -> None:
        anthropic_p = next(p for p in PROVIDERS if p.name == "anthropic")
        models = list_provider_models(anthropic_p)
        self.assertGreater(len(models), 0)


class InteractiveModelSelectTests(unittest.TestCase):
    """Test the interactive /model flow in LLMCApplication."""

    def _make_app(self, tmp_dir: str):
        from llmc.app import LLMCApplication

        root = Path(tmp_dir)
        (root / "sessions").mkdir()
        (root / "roles").mkdir()
        (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
        self._env_patcher = patch.dict(os.environ, {"LLMC_CONFIG_DIR": str(root)})
        self._env_patcher.start()
        self.addCleanup(self._env_patcher.stop)
        return LLMCApplication(root_dir=root, provider_override="mock")

    def test_model_with_args_still_does_direct_switch(self) -> None:
        with TemporaryDirectory() as tmp:
            app = self._make_app(tmp)
            outcome = app._handle_command("model", ["openai/gpt-4o"])
            self.assertEqual(app.current_model, "openai/gpt-4o")
            self.assertIn("openai/gpt-4o", outcome.message)

    def test_model_no_args_cancel_at_provider(self) -> None:
        with TemporaryDirectory() as tmp:
            app = self._make_app(tmp)
            # Simulate user pressing 'q' at provider selection
            with patch.object(app.console, "select_from_list", return_value=None):
                outcome = app._handle_command("model", [])
            self.assertIn("Cancelled", outcome.message)

    def test_model_no_args_cancel_at_model(self) -> None:
        with TemporaryDirectory() as tmp:
            app = self._make_app(tmp)
            # Select ollama (index 0), then cancel at model selection
            call_count = [0]

            def mock_select(items, prompt="", current=""):
                call_count[0] += 1
                if call_count[0] == 1:
                    return 0  # pick ollama
                return None  # cancel at model

            with patch.object(app.console, "select_from_list", side_effect=mock_select):
                with patch.object(app.console, "prompt_input", return_value=None):
                    with patch("llmc.app.list_provider_models", return_value=["qwen3.5:9b"]):
                        outcome = app._handle_command("model", [])
            self.assertIn("Cancelled", outcome.message)

    def test_model_interactive_selects_ollama_model(self) -> None:
        with TemporaryDirectory() as tmp:
            app = self._make_app(tmp)
            call_count = [0]

            def mock_select(items, prompt="", current=""):
                call_count[0] += 1
                if call_count[0] == 1:
                    return 0  # pick ollama
                return 0  # pick first model

            with patch.object(app.console, "select_from_list", side_effect=mock_select):
                with patch.object(app.console, "prompt_input", return_value=None):  # keep default URL
                    with patch("llmc.app.list_provider_models", return_value=["qwen3.5:9b"]):
                        outcome = app._handle_command("model", [])
            self.assertEqual(app.current_model, "ollama/qwen3.5:9b")

    def test_model_interactive_api_key_provider(self) -> None:
        with TemporaryDirectory() as tmp:
            app = self._make_app(tmp)
            call_count = [0]

            def mock_select(items, prompt="", current=""):
                call_count[0] += 1
                if call_count[0] == 1:
                    return 1  # pick openai
                return 0  # pick first model

            old_key = os.environ.pop("OPENAI_API_KEY", None)
            try:
                with patch.object(app.console, "select_from_list", side_effect=mock_select):
                    with patch.object(app.console, "prompt_input", return_value="sk-test-key"):
                        with patch("llmc.app.list_provider_models", return_value=["gpt-4o"]):
                            with patch("llmc.auth.CREDENTIALS_DIR", Path(tmp) / "creds"):
                                with patch("llmc.app.is_authenticated", return_value=False):
                                    outcome = app._handle_command("model", [])
                self.assertEqual(app.current_model, "openai/gpt-4o")
            finally:
                if old_key is not None:
                    os.environ["OPENAI_API_KEY"] = old_key
                else:
                    os.environ.pop("OPENAI_API_KEY", None)


if __name__ == "__main__":
    unittest.main()
