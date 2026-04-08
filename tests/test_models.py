import unittest

from llmc.models import ContentScores, MessageMeta, SubagentResult, SubagentTask


class ContentScoresTests(unittest.TestCase):
    def test_importance_composite(self) -> None:
        scores = ContentScores(significance=1.0, practical_utility=1.0, completeness=1.0,
                               urgency=1.0, originality=1.0, accuracy=1.0, credibility=1.0)
        self.assertAlmostEqual(scores.importance, 1.0)

    def test_importance_zero_default(self) -> None:
        scores = ContentScores()
        self.assertAlmostEqual(scores.importance, 0.0)

    def test_from_dict_parses_fields(self) -> None:
        scores = ContentScores.from_dict({"significance": 0.8, "clarity": 0.6, "unknown_field": 0.9})
        self.assertAlmostEqual(scores.significance, 0.8)
        self.assertAlmostEqual(scores.clarity, 0.6)
        self.assertAlmostEqual(scores.credibility, 0.0)  # not set

    def test_from_dict_clamps_values(self) -> None:
        scores = ContentScores.from_dict({"significance": 1.5, "accuracy": -0.3})
        self.assertAlmostEqual(scores.significance, 1.0)
        self.assertAlmostEqual(scores.accuracy, 0.0)

    def test_to_dict_roundtrip(self) -> None:
        original = ContentScores(significance=0.7, practical_utility=0.5)
        restored = ContentScores.from_dict(original.to_dict())
        self.assertAlmostEqual(restored.significance, 0.7)
        self.assertAlmostEqual(restored.practical_utility, 0.5)


class MessageMetaTests(unittest.TestCase):
    def test_from_dict_legacy_importance(self) -> None:
        """Backward compat: old format with 'importance' float maps to scores."""
        meta = MessageMeta.from_dict(
            {
                "tags": ["#general"],
                "summary": "summary",
                "importance": "medium",
                "context": "project:default",
                "tag_scores": {"#general": "0.7"},
            }
        )
        # "medium" maps to 0.5, spread across all composite fields
        self.assertAlmostEqual(meta.scores.significance, 0.5)
        self.assertAlmostEqual(meta.scores.practical_utility, 0.5)
        self.assertAlmostEqual(meta.scores.completeness, 0.5)
        # Composite importance should equal the original value
        self.assertAlmostEqual(meta.importance, 0.5)
        self.assertEqual(meta.tag_scores, {"#general": 0.7})

    def test_from_dict_new_scores_format(self) -> None:
        meta = MessageMeta.from_dict(
            {
                "tags": ["#python"],
                "summary": "semantic essence",
                "scores": {"significance": 0.8, "clarity": 0.9, "practical_utility": 0.6},
                "context": "project:default",
                "tag_scores": {"#python": 0.9},
            }
        )
        self.assertAlmostEqual(meta.scores.significance, 0.8)
        self.assertAlmostEqual(meta.scores.clarity, 0.9)
        self.assertGreater(meta.importance, 0.0)

    def test_to_dict_outputs_scores_not_importance(self) -> None:
        meta = MessageMeta(tags=["#test"], summary="test", scores=ContentScores(significance=0.5))
        d = meta.to_dict()
        self.assertIn("scores", d)
        self.assertNotIn("importance", d)
        self.assertAlmostEqual(d["scores"]["significance"], 0.5)


class SubagentModelsTests(unittest.TestCase):
    def test_subagent_task_defaults(self) -> None:
        task = SubagentTask(description="test task")
        self.assertEqual(task.tags, [])
        self.assertEqual(task.provider, "mock")

    def test_subagent_result_fields(self) -> None:
        task = SubagentTask(description="analyze code", tags=["#python"])
        result = SubagentResult(task=task, role="researcher", response="done", success=True)
        self.assertTrue(result.success)
        self.assertEqual(result.role, "researcher")


if __name__ == "__main__":
    unittest.main()