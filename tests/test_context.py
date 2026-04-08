import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from llmc.config import AppConfig
from llmc.context import ContextManager
from llmc.models import ContentScores, Message, MessageMeta
from llmc.utils import extract_keywords, keyword_overlap


class KeywordUtilsTests(unittest.TestCase):
    def test_extract_keywords_filters_stopwords(self) -> None:
        kw = extract_keywords("the weather in Kyiv is very nice today")
        self.assertIn("weather", kw)
        self.assertIn("kyiv", kw)
        self.assertIn("nice", kw)
        self.assertNotIn("the", kw)
        self.assertNotIn("is", kw)
        self.assertNotIn("in", kw)

    def test_keyword_overlap_identical(self) -> None:
        self.assertAlmostEqual(keyword_overlap({"python", "code"}, {"python", "code"}), 1.0)

    def test_keyword_overlap_partial(self) -> None:
        self.assertAlmostEqual(keyword_overlap({"python", "code", "test"}, {"python", "docs"}), 1.0 / 3.0, places=5)

    def test_keyword_overlap_empty_query(self) -> None:
        self.assertAlmostEqual(keyword_overlap(set(), {"python"}), 0.0)


class ContextTests(unittest.TestCase):
    def test_score_message_prefers_matching_tags_and_recency(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            manager = ContextManager(Path(tmp_dir), AppConfig())
            recent = Message(
                role="assistant",
                content="recent",
                meta=MessageMeta(
                    tags=["#python"],
                    scores=ContentScores(significance=0.8, practical_utility=0.8),
                    context="project:default",
                    tag_scores={"#python": 1.0},
                ),
                ts=datetime.now(timezone.utc).isoformat(),
            )
            old = Message(
                role="assistant",
                content="old",
                meta=MessageMeta(
                    tags=["#docs"],
                    scores=ContentScores(significance=0.2, practical_utility=0.2),
                    context="project:default",
                    tag_scores={"#docs": 0.3},
                ),
                ts=(datetime.now(timezone.utc) - timedelta(days=10)).isoformat(),
            )
            self.assertGreater(manager.score_message(recent, ["#python"]), manager.score_message(old, ["#python"]))

    def test_score_message_keyword_boost(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            manager = ContextManager(Path(tmp_dir), AppConfig())
            msg = Message(
                role="assistant",
                content="Python decorators are powerful for metaprogramming",
                meta=MessageMeta(
                    tags=["#python"],
                    scores=ContentScores(significance=0.5, practical_utility=0.5),
                    context="project:default",
                    tag_scores={"#python": 0.5},
                ),
                ts=datetime.now(timezone.utc).isoformat(),
            )
            score_no_kw = manager.score_message(msg, ["#python"])
            score_with_kw = manager.score_message(msg, ["#python"], query_keywords={"python", "decorators"})
            self.assertGreater(score_with_kw, score_no_kw)

    def test_assemble_context_has_four_layers(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            (root / "roles").mkdir(parents=True)
            (root / "roles" / "main_agent.ai.md").write_text("role MainAgent {}", encoding="utf-8")
            manager = ContextManager(root, AppConfig())
            assembly = manager.assemble_context([], ["#general"], "ollama/qwen3:8b")
            self.assertEqual(len(assembly.layers), 4)


if __name__ == "__main__":
    unittest.main()