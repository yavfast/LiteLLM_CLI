from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any
from urllib.request import Request, urlopen

from llmc.tools._registry import BuiltinTool, RuntimeContext, register_tool


@dataclass(slots=True)
class TavilyWebSearchTool:
    api_key: str | None
    timeout: int = 20

    name: str = "web_search_tavily"

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": (
                    "Search the web via Tavily for current information, news, weather, "
                    "finance, and general facts. Returns 1 result by default — enough for "
                    "most well-phrased questions. If the single result does not answer the "
                    "question, REFINE THE QUERY and call again; do not raise max_results "
                    "just to fish for alternatives. Context is a scarce resource."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": (
                                "Natural-language search query. Be specific — a precise "
                                "query beats a broad one backed by many results."
                            ),
                        },
                        "topic": {
                            "type": "string",
                            "enum": ["general", "news"],
                            "description": "Use 'news' for recent events and headlines; otherwise use 'general'.",
                        },
                        "max_results": {
                            "type": "integer",
                            "description": (
                                "Number of results to return. Default 1. Raise only when "
                                "you explicitly need to compare multiple sources (e.g. "
                                "conflicting facts). Each extra result costs context tokens."
                            ),
                            "default": 1,
                        },
                    },
                    "required": ["query"],
                },
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key:
            return {
                "ok": False,
                "error": "TAVILY_API_KEY is not configured",
                "query": str(arguments.get("query", "")),
            }
        query = str(arguments.get("query", "")).strip()
        topic = str(arguments.get("topic", "general")).strip() or "general"
        # [R_ARCH_07] Default 1 — model must refine the query rather than fetch bulk.
        max_results = int(arguments.get("max_results", 1) or 1)
        payload = {
            "api_key": self.api_key,
            "query": query,
            "topic": topic,
            "max_results": max(1, min(10, max_results)),
            "search_depth": "advanced",
            "include_answer": True,
            "include_raw_content": False,
        }
        request = Request(
            "https://api.tavily.com/search",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            return {"ok": False, "error": str(exc), "query": query, "topic": topic}
        normalized_results = []
        for item in result.get("results", [])[:max_results]:
            normalized_results.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": item.get("content", ""),
                    "score": item.get("score", 0),
                }
            )
        return {
            "ok": True,
            "query": query,
            "topic": topic,
            "answer": result.get("answer", ""),
            "results": normalized_results,
        }


@register_tool("web_search_tavily", idempotent=True)
def _factory(ctx: RuntimeContext) -> BuiltinTool:
    return TavilyWebSearchTool(api_key=ctx.env.get("TAVILY_API_KEY"))
