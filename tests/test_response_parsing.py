"""Tests for parse_structured_response robustness ([R_ERR_02]).

Covers tolerance of non-canonical shapes that real models produce:
  * response as {"text": "..."} or nested dict
  * response as a list of chunks
  * JSON embedded in surrounding prose
  * fenced JSON with various layouts
"""

from __future__ import annotations

import json
import unittest

from llmc.providers import parse_structured_response


class ResponseFieldCoercionTests(unittest.TestCase):
    def test_string_response_passes_through(self) -> None:
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": "hello world",
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "hello world")

    def test_response_as_object_with_text_key(self) -> None:
        # [Option 3] The exact shape reported by the user.
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": {"text": "unwrapped answer"},
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "unwrapped answer")

    def test_response_as_object_with_content_key(self) -> None:
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": {"content": "content-key answer"},
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "content-key answer")

    def test_response_as_nested_object(self) -> None:
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": {"message": {"text": "doubly nested"}},
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "doubly nested")

    def test_response_as_list_of_strings(self) -> None:
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": ["line one", "line two"],
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "line one\nline two")

    def test_response_as_list_of_chunk_objects(self) -> None:
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": [
                {"text": "alpha"},
                {"text": "beta"},
            ],
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "alpha\nbeta")

    def test_response_null_triggers_fallback_extraction(self) -> None:
        # response=None → falls back to _extract_fallback_response, which
        # picks up sibling "answer"/"content" etc.
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": None,
            "answer": "sibling answer",
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "sibling answer")

    def test_response_as_primitive(self) -> None:
        raw = json.dumps({
            "user_meta": {},
            "assistant_meta": {},
            "response": 42,
        })
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "42")


class EmbeddedJsonExtractionTests(unittest.TestCase):
    def test_json_wrapped_in_prose_prefix(self) -> None:
        raw = 'Here is the JSON you requested:\n{"response": "embedded answer"}'
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "embedded answer")

    def test_json_wrapped_in_prose_suffix(self) -> None:
        raw = '{"response": "before noise"} -- trailing commentary'
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "before noise")

    def test_string_with_brace_inside(self) -> None:
        # Ensure the balanced-brace scanner respects string quoting.
        raw = 'prelude {"response": "contains } literal"}'
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "contains } literal")

    def test_not_json_at_all_falls_back_to_raw(self) -> None:
        raw = "this is not JSON anywhere"
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, raw)


class FenceHandlingTests(unittest.TestCase):
    def test_fenced_json_with_language_tag(self) -> None:
        raw = '```json\n{"response": "fenced"}\n```'
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "fenced")

    def test_fenced_json_without_language_tag(self) -> None:
        raw = '```\n{"response": "bare fence"}\n```'
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "bare fence")

    def test_fenced_json_with_trailing_whitespace(self) -> None:
        raw = '```json\n{"response": "padded"}\n```   \n\n'
        result = parse_structured_response(raw, user_text="q", file_refs=[])
        self.assertEqual(result.response, "padded")


if __name__ == "__main__":
    unittest.main()
