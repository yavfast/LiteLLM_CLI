import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[1]
LIVE_ENABLED = os.environ.get("LLMC_RUN_LIVE_TESTS") == "1"


def _base_env() -> dict[str, str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO / "src")
    token = env.get("GITHUB_COPILOT_TOKEN", "")
    if token and "GITHUB_COPILOT_TOKEN_DIR" not in env:
        token_dir = tempfile.mkdtemp(prefix="llmc-copilot-")
        env["GITHUB_COPILOT_TOKEN_DIR"] = token_dir
        Path(token_dir, "access-token").write_text(token, encoding="utf-8")
    return env


def _run_json(prompt: str, model: str, extra_env: dict[str, str] | None = None) -> dict:
    env = _base_env()
    if extra_env:
        env.update(extra_env)
    completed = subprocess.run(
        [sys.executable, "-m", "llmc", "run", prompt, "--model", model, "--json"],
        cwd=REPO,
        text=True,
        capture_output=True,
        check=False,
        env=env,
    )
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr.strip() or completed.stdout.strip())
    return json.loads(completed.stdout)


@unittest.skipUnless(LIVE_ENABLED, "Set LLMC_RUN_LIVE_TESTS=1 to run live model integration tests")
class LiveIntegrationFlowTests(unittest.TestCase):
    def test_ollama_weather_kyiv(self) -> None:
        payload = _run_json(
            "Use built-in tools. Provide a 5 day weather forecast for Kyiv with sources.",
            "ollama/qwen3.5:9b",
        )
        self.assertTrue(payload["tool_traces"])
        self.assertIn("weather", payload["response"].lower())

    def test_ollama_currency_rates(self) -> None:
        payload = _run_json(
            "Use built-in tools. Give current exchange rates for UAH, USD and EUR and summarize them.",
            "ollama/qwen3.5:9b",
        )
        self.assertTrue(payload["tool_traces"])
        self.assertTrue(any(code in payload["response"].upper() for code in ["UAH", "USD", "EUR"]))

    def test_ollama_news_overview(self) -> None:
        payload = _run_json(
            "Use built-in tools. Give a concise overview of the latest news in Ukraine and the world.",
            "ollama/qwen3.5:9b",
        )
        self.assertTrue(payload["tool_traces"])
        self.assertIn("ukraine", payload["response"].lower())

    def test_ollama_system_status(self) -> None:
        payload = _run_json(
            "Use built-in tools. Check CPU, RAM and storage status on this machine.",
            "ollama/qwen3.5:9b",
        )
        self.assertTrue(payload["tool_traces"])
        self.assertTrue(any(tool["tool"] == "system_status" for tool in payload["tool_traces"]))

    def test_github_copilot_weather_kyiv(self) -> None:
        token = os.environ.get("GITHUB_COPILOT_TOKEN", "")
        self.assertTrue(token, "GITHUB_COPILOT_TOKEN must be set")
        payload = _run_json(
            "Use built-in tools. Provide a 5 day weather forecast for Kyiv with sources.",
            "github_copilot/gpt-5-mini",
            {"GITHUB_COPILOT_TOKEN": token},
        )
        self.assertTrue(payload["tool_traces"])


if __name__ == "__main__":
    unittest.main()