import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


class CLITests(unittest.TestCase):
    def test_run_command_with_mock_provider(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["PYTHONPATH"] = str(repo / "src")
        completed = subprocess.run(
            [sys.executable, "-m", "llmc", "run", "hello world", "--provider", "mock", "--json"],
            cwd=repo,
            text=True,
            capture_output=True,
            check=False,
            env=env,
        )
        self.assertEqual(completed.returncode, 0)
        payload = json.loads(completed.stdout)
        self.assertIn("response", payload)

    def test_run_command_accepts_model_override(self) -> None:
        repo = Path(__file__).resolve().parents[1]
        env = os.environ.copy()
        env["PYTHONPATH"] = str(repo / "src")
        completed = subprocess.run(
            [sys.executable, "-m", "llmc", "run", "hello weather", "--provider", "mock", "--model", "mock/dev", "--json"],
            cwd=repo,
            text=True,
            capture_output=True,
            check=False,
            env=env,
        )
        self.assertEqual(completed.returncode, 0)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["model"], "mock/dev")
        self.assertIn("tool_traces", payload)


if __name__ == "__main__":
    unittest.main()