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


    def test_provider_dedupes_identical_tool_calls(self) -> None:
        """Same (name, args) tool call issued twice must execute only once; second call is cached."""
        calls: list[dict] = []

        def fake_completion(**kwargs):
            calls.append(kwargs)
            if len(calls) == 1:
                # LLM emits two identical tool_calls in a single response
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
                                            "arguments": '{"query":"weather kyiv"}',
                                        },
                                    },
                                    {
                                        "id": "call-2",
                                        "type": "function",
                                        "function": {
                                            "name": "web_search_tavily",
                                            "arguments": '{"query":"weather kyiv"}',
                                        },
                                    },
                                ],
                            }
                        }
                    ]
                }
            return {"choices": [{"message": {"content": "final answer", "tool_calls": []}}]}

        executed: list[tuple[str, dict]] = []

        def tool_executor(name: str, arguments: dict) -> dict:
            executed.append((name, arguments))
            return {"ok": True, "answer": "forecast"}

        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            result = provider.complete(
                prompt="INSTRUCTIONS:\nReturn JSON\n\nUSER_MESSAGE:\nweather",
                model="ollama/qwen3.5:9b",
                tools=[{"type": "function", "function": {"name": "web_search_tavily"}}],
                tool_executor=tool_executor,
                thinking="none",
            )

        self.assertEqual(len(executed), 1, "duplicate tool call should be cached, not re-executed")
        self.assertEqual(len(result.tool_traces), 2, "both tool calls must appear in traces")
        self.assertTrue(result.tool_traces[1].get("cached"), "second trace must be marked cached")
        # LLM-facing tool message content must be the pristine result (no leaked cached flag)
        self.assertNotIn("cached", result.tool_traces[1]["result"])
        self.assertEqual(result.content, "final answer")

    def test_provider_does_not_dedupe_different_arguments(self) -> None:
        """Tool calls with different args must execute separately."""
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
                                            "arguments": '{"query":"kyiv weather"}',
                                        },
                                    },
                                    {
                                        "id": "call-2",
                                        "type": "function",
                                        "function": {
                                            "name": "web_search_tavily",
                                            "arguments": '{"query":"lviv weather"}',
                                        },
                                    },
                                ],
                            }
                        }
                    ]
                }
            return {"choices": [{"message": {"content": "done", "tool_calls": []}}]}

        executed: list[tuple[str, dict]] = []
        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            provider.complete(
                prompt="INSTRUCTIONS:\nReturn JSON\n\nUSER_MESSAGE:\nweather",
                model="ollama/qwen3.5:9b",
                tools=[{"type": "function", "function": {"name": "web_search_tavily"}}],
                tool_executor=lambda n, a: (executed.append((n, a)) or {"ok": True}),
                thinking="none",
            )
        self.assertEqual(len(executed), 2, "different args must both execute")

    def test_provider_does_not_dedupe_mutable_tool(self) -> None:
        """shell_execute is not in the dedup whitelist — identical calls must re-run."""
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
                                        "id": "c1",
                                        "type": "function",
                                        "function": {"name": "shell_execute", "arguments": '{"command":"ls"}'},
                                    },
                                    {
                                        "id": "c2",
                                        "type": "function",
                                        "function": {"name": "shell_execute", "arguments": '{"command":"ls"}'},
                                    },
                                ],
                            }
                        }
                    ]
                }
            return {"choices": [{"message": {"content": "done", "tool_calls": []}}]}

        executed: list[tuple[str, dict]] = []
        provider = LiteLLMRuntimeProvider()
        with patch("litellm.completion", side_effect=fake_completion):
            provider.complete(
                prompt="INSTRUCTIONS:\nX\n\nUSER_MESSAGE:\nlist",
                model="ollama/qwen3.5:9b",
                tools=[{"type": "function", "function": {"name": "shell_execute"}}],
                tool_executor=lambda n, a: (executed.append((n, a)) or {"ok": True}),
                thinking="none",
            )
        self.assertEqual(len(executed), 2, "shell_execute must not be deduped")


if __name__ == "__main__":
    unittest.main()