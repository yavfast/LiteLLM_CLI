import unittest
from unittest.mock import patch

from llmc.providers import LiteLLMRuntimeProvider


class ProviderToolLoopTests(unittest.TestCase):
    def test_provider_executes_tool_calls_and_returns_final_content(self) -> None:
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
                                        "id": "call-1",
                                        "type": "function",
                                        "function": {
                                            "name": "web_search_tavily",
                                            "arguments": '{"query":"weather kyiv","max_results":3}',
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
                            "content": '{"user_meta": {}, "assistant_meta": {}, "response": "tool-backed answer"}',
                            "tool_calls": [],
                        }
                    }
                ]
            }

        executed: list[tuple[str, dict]] = []

        def tool_executor(name: str, arguments: dict) -> dict:
            executed.append((name, arguments))
            return {"ok": True, "answer": "Kyiv forecast"}

        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            result = provider.complete(
                prompt="INSTRUCTIONS:\nReturn JSON\n\nUSER_MESSAGE:\nweather in Kyiv",
                model="ollama/qwen3.5:9b",
                tools=[{"type": "function", "function": {"name": "web_search_tavily"}}],
                tool_executor=tool_executor,
                thinking="none",
            )

        self.assertEqual(result.content, '{"user_meta": {}, "assistant_meta": {}, "response": "tool-backed answer"}')
        self.assertEqual(result.tool_traces[0]["tool"], "web_search_tavily")
        self.assertEqual(executed[0][0], "web_search_tavily")
        self.assertEqual(executed[0][1]["query"], "weather kyiv")
        self.assertNotIn("reasoning_effort", calls[0])
        self.assertNotIn("reasoning_effort", calls[1])

    def test_provider_retries_without_tools_on_blank_content(self) -> None:
        calls: list[dict] = []

        def fake_completion(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                return {"choices": [{"message": {"content": "", "tool_calls": []}}]}
            return {"choices": [{"message": {"content": "plain answer", "tool_calls": []}}]}

        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            result = provider.complete(
                prompt="INSTRUCTIONS:\nReturn JSON\n\nUSER_MESSAGE:\nhello",
                model="ollama/qwen3.5:9b",
                tools=[{"type": "function", "function": {"name": "web_search_tavily"}}],
                tool_executor=lambda *_: {"ok": True},
                thinking="none",
            )

        self.assertEqual(result.content, "plain answer")
        self.assertIn("tools", calls[0])
        self.assertNotIn("tools", calls[1])
        self.assertNotIn("reasoning_effort", calls[0])
        self.assertNotIn("reasoning_effort", calls[1])


if __name__ == "__main__":
    unittest.main()