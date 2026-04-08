import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from llmc.models import SubagentResult, SubagentTask
from llmc.subagents import format_multi_results, spawn_subagents


class SpawnSubagentsTests(unittest.TestCase):
    def test_spawn_subagents_empty_list(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            results = spawn_subagents(Path(tmp_dir), [])
        self.assertEqual(results, [])

    @patch("llmc.subagents.spawn_subagent")
    @patch("llmc.subagents.RoleRegistry")
    def test_spawn_subagents_returns_results(self, mock_registry_cls, mock_spawn) -> None:
        mock_registry_cls.return_value.resolve_for_tags.return_value = "researcher"
        mock_spawn.return_value = "result text"

        tasks = [
            SubagentTask(description="task one", tags=["#python"]),
            SubagentTask(description="task two", tags=["#docs"]),
        ]
        with TemporaryDirectory() as tmp_dir:
            results = spawn_subagents(Path(tmp_dir), tasks, max_workers=2)

        self.assertEqual(len(results), 2)
        self.assertTrue(all(r.success for r in results))

    def test_format_multi_results_empty(self) -> None:
        self.assertEqual(format_multi_results([]), "No subagent results.")

    def test_format_multi_results_formats_markdown(self) -> None:
        task = SubagentTask(description="analyze")
        results = [SubagentResult(task=task, role="researcher", response="done", success=True)]
        formatted = format_multi_results(results)
        self.assertIn("### Subagent 1 [OK]", formatted)
        self.assertIn("researcher", formatted)


if __name__ == "__main__":
    unittest.main()
