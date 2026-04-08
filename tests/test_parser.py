import unittest

from llmc.parser import infer_tags, parse_user_input


class ParserTests(unittest.TestCase):
    def test_parse_plain_input_with_file_refs(self) -> None:
        parsed = parse_user_input("@docs/project_concept.md Explain this")
        self.assertEqual(parsed.file_refs, ["docs/project_concept.md"])
        self.assertEqual(parsed.text, "Explain this")
        self.assertFalse(parsed.is_slash_command)

    def test_parse_slash_command(self) -> None:
        parsed = parse_user_input("/model ollama/qwen3:8b")
        self.assertTrue(parsed.is_slash_command)
        self.assertEqual(parsed.command_name, "model")
        self.assertEqual(parsed.command_args, ["ollama/qwen3:8b"])

    def test_infer_tags_uses_keywords_and_extensions(self) -> None:
        tags = infer_tags("Please review this bug", ["src/main.py"])
        self.assertIn("#review", tags)
        self.assertIn("#bug", tags)
        self.assertIn("#python", tags)


if __name__ == "__main__":
    unittest.main()