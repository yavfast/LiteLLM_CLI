import unittest

from llmc.models import ContentScores, MessageMeta, SubagentResult, SubagentTask


class ContentScoresTests(unittest.TestCase):
    def test_importance_composite(self) -> None:
        scores = ContentScores(value=1.0, significance=1.0, practical_utility=1.0, completeness=1.0,
                               urgency=1.0, originality=1.0, accuracy=1.0, credibility=1.0)
        self.assertAlmostEqual(scores.importance, 1.0)

    def test_importance_zero_default(self) -> None:
        scores = ContentScores()
        self.assertAlmostEqual(scores.importance, 0.0)

    def test_importance_falls_back_to_value(self) -> None:
        """When no detailed scores set, importance equals value."""
        scores = ContentScores(value=0.7)
        self.assertAlmostEqual(scores.importance, 0.7)

    def test_importance_prefers_detailed_over_value(self) -> None:
        """When detailed scores present, importance uses composite formula, not value."""
        scores = ContentScores(value=0.3, significance=0.8, practical_utility=0.6)
        detailed = 0.25 * 0.8 + 0.20 * 0.6
        self.assertAlmostEqual(scores.importance, detailed)

    def test_from_dict_parses_value(self) -> None:
        scores = ContentScores.from_dict({"value": 0.6, "clarity": 0.9})
        self.assertAlmostEqual(scores.value, 0.6)
        self.assertAlmostEqual(scores.clarity, 0.9)

    def test_from_dict_parses_fields(self) -> None:
        scores = ContentScores.from_dict({"significance": 0.8, "clarity": 0.6, "unknown_field": 0.9})
        self.assertAlmostEqual(scores.significance, 0.8)
        self.assertAlmostEqual(scores.clarity, 0.6)
        self.assertAlmostEqual(scores.credibility, 0.0)  # not set

    def test_from_dict_clamps_values(self) -> None:
        scores = ContentScores.from_dict({"value": 1.5, "significance": 1.5, "accuracy": -0.3})
        self.assertAlmostEqual(scores.value, 1.0)
        self.assertAlmostEqual(scores.significance, 1.0)
        self.assertAlmostEqual(scores.accuracy, 0.0)

    def test_to_dict_sparse(self) -> None:
        """to_dict emits only value and non-zero fields."""
        scores = ContentScores(value=0.5, significance=0.7)
        d = scores.to_dict()
        self.assertAlmostEqual(d["value"], 0.5)
        self.assertAlmostEqual(d["significance"], 0.7)
        self.assertNotIn("credibility", d)
        self.assertNotIn("clarity", d)

    def test_to_dict_roundtrip(self) -> None:
        original = ContentScores(value=0.6, significance=0.7, practical_utility=0.5)
        restored = ContentScores.from_dict(original.to_dict())
        self.assertAlmostEqual(restored.value, 0.6)
        self.assertAlmostEqual(restored.significance, 0.7)
        self.assertAlmostEqual(restored.practical_utility, 0.5)

    def test_to_dict_value_only(self) -> None:
        """Minimal scores with just value."""
        scores = ContentScores(value=0.3)
        d = scores.to_dict()
        self.assertEqual(d, {"value": 0.3})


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
        # "medium" maps to 0.5, spread across all composite fields + value
        self.assertAlmostEqual(meta.scores.value, 0.5)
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
                "scores": {"value": 0.7, "significance": 0.8, "clarity": 0.9, "practical_utility": 0.6},
                "context": "project:default",
                "tag_scores": {"#python": 0.9},
            }
        )
        self.assertAlmostEqual(meta.scores.value, 0.7)
        self.assertAlmostEqual(meta.scores.significance, 0.8)
        self.assertAlmostEqual(meta.scores.clarity, 0.9)
        self.assertGreater(meta.importance, 0.0)

    def test_from_dict_value_only_scores(self) -> None:
        """Minimal scores: just value, no detailed fields."""
        meta = MessageMeta.from_dict(
            {
                "tags": ["#general"],
                "summary": "greeting",
                "scores": {"value": 0.1},
                "context": "project:default",
                "tag_scores": {"#general": 0.5},
            }
        )
        self.assertAlmostEqual(meta.scores.value, 0.1)
        self.assertAlmostEqual(meta.importance, 0.1)

    def test_to_dict_outputs_sparse_scores(self) -> None:
        meta = MessageMeta(tags=["#test"], summary="test", scores=ContentScores(value=0.5, significance=0.5))
        d = meta.to_dict()
        self.assertIn("scores", d)
        self.assertNotIn("importance", d)
        self.assertAlmostEqual(d["scores"]["value"], 0.5)
        self.assertAlmostEqual(d["scores"]["significance"], 0.5)
        self.assertNotIn("credibility", d["scores"])


class SubagentModelsTests(unittest.TestCase):
    def test_subagent_task_defaults(self) -> None:
        task = SubagentTask(description="test task")
        self.assertEqual(task.tags, [])
        self.assertEqual(task.provider, "auto")

    def test_subagent_result_fields(self) -> None:
        task = SubagentTask(description="analyze code", tags=["#python"])
        result = SubagentResult(task=task, role="researcher", response="done", success=True)
        self.assertTrue(result.success)
        self.assertEqual(result.role, "researcher")


if __name__ == "__main__":
    unittest.main()
