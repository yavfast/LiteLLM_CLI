from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Protocol
from urllib.request import urlopen

from llmc.config import AppConfig
from llmc.models import ContentScores, MessageMeta, ProviderResult, StructuredLLMResponse
from llmc.parser import infer_tags


class LLMProvider(Protocol):
    def complete(
        self,
        prompt: str,
        model: str,
        tools: list[dict[str, Any]] | None = None,
        tool_executor: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        thinking: str | None = None,
    ) -> ProviderResult: ...

    def list_models(self) -> list[str]: ...


# Tools whose output is a pure function of arguments within a single turn —
# safe to dedupe identical calls. Mutable tools (shell_execute) are excluded
# because re-running them can be the user's intent.
_DEDUPABLE_TOOLS: frozenset[str] = frozenset({
    "web_search_tavily",
    "system_status",
    "current_datetime",
})


@dataclass(slots=True)
class LiteLLMRuntimeProvider:
    def complete(
        self,
        prompt: str,
        model: str,
        tools: list[dict[str, Any]] | None = None,
        tool_executor: Callable[[str, dict[str, Any]], dict[str, Any]] | None = None,
        thinking: str | None = None,
    ) -> ProviderResult:
        from litellm import completion  # type: ignore[import-not-found]

        messages = _prompt_to_messages(prompt)
        tool_traces: list[dict[str, Any]] = []
        # Dedup cache — identical (name, args) tool calls reuse the first
        # result instead of re-issuing the network request. Scoped to
        # idempotent/read-only tools; mutable tools like shell_execute
        # may be legitimately re-run and are never deduped.
        tool_result_cache: dict[tuple[str, str], dict[str, Any]] = {}
        resolved_thinking = (thinking or "none").strip().lower()
        for _ in range(8):
            kwargs: dict[str, Any] = {"model": model, "messages": messages}
            if resolved_thinking not in ("default", "none"):
                kwargs["reasoning_effort"] = resolved_thinking
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = "auto"
            response = _call_with_auth_retry(completion, kwargs, model)
            message = _extract_message(response)
            content = str(message.get("content") or "")
            tool_calls = message.get("tool_calls") or []
            if not content.strip() and not tool_calls and tools:
                retry_kwargs: dict[str, Any] = {"model": model, "messages": messages}
                if resolved_thinking not in ("default", "none"):
                    retry_kwargs["reasoning_effort"] = resolved_thinking
                response = completion(**retry_kwargs)
                message = _extract_message(response)
                content = str(message.get("content") or "")
                tool_calls = message.get("tool_calls") or []
            if tool_calls and tool_executor is not None:
                assistant_message: dict[str, Any] = {"role": "assistant", "content": content}
                assistant_message["tool_calls"] = tool_calls
                messages.append(assistant_message)
                for tool_call in tool_calls:
                    function = tool_call.get("function", {})
                    name = str(function.get("name", ""))
                    raw_arguments = function.get("arguments", {})
                    arguments = _parse_tool_arguments(raw_arguments)
                    dedupable = name in _DEDUPABLE_TOOLS
                    cache_key = (name, json.dumps(arguments, ensure_ascii=False, sort_keys=True))
                    cached = tool_result_cache.get(cache_key) if dedupable else None
                    if cached is not None:
                        result = cached
                        tool_traces.append({"tool": name, "arguments": arguments, "result": result, "cached": True})
                    else:
                        result = tool_executor(name, arguments)
                        if dedupable:
                            tool_result_cache[cache_key] = result
                        tool_traces.append({"tool": name, "arguments": arguments, "result": result})
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.get("id", name),
                            "name": name,
                            "content": json.dumps(result, ensure_ascii=False),
                        }
                    )
                continue
            return ProviderResult(content=content, model=model, tool_traces=tool_traces, thinking=resolved_thinking)
        # Loop exhausted — force a final text response without tools
        final_kwargs: dict[str, Any] = {"model": model, "messages": messages}
        if resolved_thinking not in ("default", "none"):
            final_kwargs["reasoning_effort"] = resolved_thinking
        try:
            final_response = completion(**final_kwargs)
            final_content = str(_extract_message(final_response).get("content") or "")
        except Exception:
            final_content = ""
        if not final_content.strip():
            final_content = "Tool-calling loop exceeded max rounds. Collected tool data:\n" + "\n".join(
                f"- {t['tool']}: {json.dumps(t['result'], ensure_ascii=False)}" for t in tool_traces[-3:]
            )
        return ProviderResult(
            content=final_content,
            model=model,
            tool_traces=tool_traces,
            thinking=resolved_thinking,
        )

    def list_models(self) -> list[str]:
        return []


@dataclass(slots=True)
class OllamaModelProvider:
    base_url: str

    def list_models(self) -> list[str]:
        try:
            with urlopen(f"{self.base_url}/api/tags", timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            return []
        return [f"ollama/{item['name']}" for item in payload.get("models", [])]


def resolve_provider(config: AppConfig, model: str) -> LLMProvider:
    try:
        # Use local model cost map to avoid network fetch on startup
        os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "true")
        _setup_copilot_token_dir(config)
        _apply_stored_credentials()
        import litellm  # type: ignore[import-not-found]  # noqa: F401

        return LiteLLMRuntimeProvider()
    except ImportError:
        raise RuntimeError(
            "litellm package is not installed. Install it with: pip install litellm"
        )


def _apply_stored_credentials() -> None:
    """Load stored API keys from credential files into env vars."""
    try:
        from llmc.auth import apply_stored_credentials
        apply_stored_credentials()
    except ImportError:
        pass


def _setup_copilot_token_dir(config: AppConfig) -> None:
    """Ensure GITHUB_COPILOT_TOKEN_DIR is set so LiteLLM persists OAuth tokens."""
    copilot_cfg = config.providers.get("github_copilot", {})
    token_dir = copilot_cfg.get("token_dir", "")
    if token_dir:
        os.environ.setdefault("GITHUB_COPILOT_TOKEN_DIR", token_dir)


def setup_env_early(config: AppConfig) -> None:
    """Set env vars from config at app startup, before any litellm import."""
    _setup_copilot_token_dir(config)
    _apply_stored_credentials()


def _call_with_auth_retry(completion_fn: Callable, kwargs: dict[str, Any], model: str) -> Any:
    """Call litellm.completion, retrying once with token refresh on auth error for github_copilot."""
    try:
        return completion_fn(**kwargs)
    except Exception as exc:
        exc_str = str(exc).lower()
        exc_name = type(exc).__name__.lower()
        is_auth_error = (
            "auth" in exc_name or "auth" in exc_str
            or "401" in exc_str or "403" in exc_str
            or "refresh api key" in exc_str
        )
        if is_auth_error and model.startswith("github_copilot/"):
            try:
                from llmc.auth import refresh_copilot_token
                ok, msg = refresh_copilot_token()
                if ok:
                    return completion_fn(**kwargs)
            except Exception:
                pass
        raise


def list_available_models(config: AppConfig, current_model: str) -> list[str]:
    models: list[str] = []
    ollama_cfg = config.providers.get("ollama", {})
    base_url = ollama_cfg.get("base_url", "http://localhost:11434")
    models.extend(OllamaModelProvider(base_url=base_url).list_models())
    if current_model not in models:
        models.insert(0, current_model)
    return models


def get_model_context_size(model: str, default: int = 8192) -> int:
    """Get the model's max input token count from litellm, or return default."""
    import io
    import sys

    try:
        import litellm  # type: ignore[import-not-found]
        # Suppress litellm's "Provider List" warnings printed to stdout/stderr
        old_stdout, old_stderr = sys.stdout, sys.stderr
        sys.stdout = io.StringIO()
        sys.stderr = io.StringIO()
        try:
            info = litellm.get_model_info(model)
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr
        max_input = info.get("max_input_tokens") or info.get("max_tokens") or 0
        if max_input <= 0:
            return default
        # Cap ollama models — local hardware is the real bottleneck
        if model.startswith("ollama/"):
            return min(max_input, 32768)
        return max_input
    except Exception:
        return default


def normalize_model_name(model: str) -> str:
    if model.startswith("github-copilot/"):
        return model.replace("github-copilot/", "github_copilot/", 1)
    return model


def summarize_text(text: str, fallback: str) -> str:
    """Fallback summary when LLM does not provide one. Extracts first meaningful sentence."""
    cleaned = re.sub(r"\s+", " ", text.strip())
    if not cleaned:
        return fallback
    # Try to extract first sentence as a rough semantic unit
    sentence_end = re.search(r"[.!?]\s", cleaned[:200])
    if sentence_end and sentence_end.end() > 20:
        return cleaned[: sentence_end.end()].strip()
    return cleaned[:160]


def _default_scores() -> ContentScores:
    """Default content scores for fallback meta when LLM doesn't return structured scores."""
    return ContentScores(value=0.4)


def _coerce_meta(data: dict | None, fallback_tags: list[str], fallback_summary: str) -> MessageMeta:
    meta = MessageMeta.from_dict(data)
    if not meta.tags:
        meta.tags = fallback_tags
    if not meta.summary:
        meta.summary = fallback_summary
    if not meta.tag_scores:
        meta.tag_scores = {tag: 0.7 for tag in meta.tags}
    if meta.scores.value < 0.01 and meta.scores.importance < 0.01:
        meta.scores = _default_scores()
    return meta


def _extract_fallback_response(data: dict, raw: str) -> str:
    """Extract a human-readable response when LLM returns JSON with empty 'response' field."""
    # Try common text fields that might contain the actual answer
    for key in ("answer", "content", "text", "message", "result"):
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    # If data looks like a tool result (has 'ok' key), format it nicely
    if "ok" in data:
        answer = data.get("answer", "")
        if answer:
            return answer
        results = data.get("results", [])
        if results:
            lines = []
            for item in results[:5]:
                if isinstance(item, dict):
                    title = item.get("title", "")
                    content = item.get("content", "")
                    lines.append(f"**{title}**\n{content[:200]}" if title else content[:200])
            if lines:
                return "\n\n".join(lines)
    # Last resort: re-serialize with readable unicode
    return json.dumps(data, ensure_ascii=False, indent=2)


def parse_structured_response(raw: str, user_text: str, file_refs: list[str]) -> StructuredLLMResponse:
    payload = raw.strip()
    if payload.startswith("```"):
        payload = payload.strip("`")
        if payload.startswith("json"):
            payload = payload[4:].strip()
    try:
        data = _parse_json_lenient(payload)
        user_tags = infer_tags(user_text, file_refs)
        user_summary = summarize_text(user_text, "User message")
        user_meta = _coerce_meta(data.get("user_meta"), user_tags, user_summary)
        assistant_response = str(data.get("response", "")).strip()
        if not assistant_response:
            # LLM returned valid JSON but empty response — try to extract useful text
            assistant_response = _extract_fallback_response(data, raw)
        assistant_tags = infer_tags(assistant_response, []) + ["#assistant"]
        assistant_summary = summarize_text(assistant_response, "Assistant response")
        assistant_meta = _coerce_meta(data.get("assistant_meta"), assistant_tags, assistant_summary)
        return StructuredLLMResponse(
            response=assistant_response,
            user_meta=user_meta,
            assistant_meta=assistant_meta,
            raw_response=raw,
        )
    except json.JSONDecodeError:
        user_tags = infer_tags(user_text, file_refs)
        response_tags = infer_tags(raw, []) + ["#assistant"]
        return StructuredLLMResponse(
            response=raw,
            user_meta=MessageMeta(
                tags=user_tags,
                summary=summarize_text(user_text, "User message"),
                scores=_default_scores(),
                context="project:default",
                tag_scores={tag: 0.7 for tag in user_tags},
            ),
            assistant_meta=MessageMeta(
                tags=response_tags,
                summary=summarize_text(raw, "Assistant response"),
                scores=_default_scores(),
                context="project:default",
                tag_scores={tag: 0.7 for tag in response_tags},
            ),
            raw_response=raw,
        )


def _extract_message(response: Any) -> dict[str, Any]:
    choice = None
    if isinstance(response, dict):
        choices = response.get("choices", [])
        choice = choices[0] if choices else {}
    else:
        choices = getattr(response, "choices", [])
        choice = choices[0] if choices else None
    if choice is None:
        return {"content": ""}
    message = choice.get("message") if isinstance(choice, dict) else getattr(choice, "message", None)
    if message is None:
        return {"content": ""}
    if isinstance(message, dict):
        message["content"] = _ensure_str_content(message.get("content"))
        return message
    tool_calls = []
    for tool_call in getattr(message, "tool_calls", []) or []:
        function = getattr(tool_call, "function", None)
        tool_calls.append(
            {
                "id": getattr(tool_call, "id", None),
                "type": getattr(tool_call, "type", "function"),
                "function": {
                    "name": getattr(function, "name", ""),
                    "arguments": getattr(function, "arguments", "{}"),
                },
            }
        )
    return {"content": _ensure_str_content(getattr(message, "content", "")), "tool_calls": tool_calls}


def _parse_json_lenient(text: str) -> dict:
    """Parse JSON, falling back to ast.literal_eval for Python-style dicts."""
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    # Try Python-style dict (single quotes, True/False/None)
    import ast
    parsed = ast.literal_eval(text)
    if isinstance(parsed, dict):
        return parsed
    raise json.JSONDecodeError("Not a JSON or Python dict", text, 0)


def _ensure_str_content(content: Any) -> str:
    """Ensure message content is always a string. Dicts/lists are serialized as JSON."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, (dict, list)):
        return json.dumps(content, ensure_ascii=False)
    return str(content)


def _parse_tool_arguments(raw_arguments: Any) -> dict[str, Any]:
    if isinstance(raw_arguments, dict):
        return raw_arguments
    if isinstance(raw_arguments, str):
        try:
            parsed = json.loads(raw_arguments)
        except json.JSONDecodeError:
            return {"input": raw_arguments}
        return parsed if isinstance(parsed, dict) else {"input": parsed}
    return {"input": raw_arguments}


def _prompt_to_messages(prompt: str) -> list[dict[str, Any]]:
    marker = "USER_MESSAGE:\n"
    if marker not in prompt:
        return [{"role": "user", "content": prompt}]
    system_prompt, user_prompt = prompt.split(marker, 1)

    history_messages: list[dict[str, Any]] = []
    system_text = system_prompt
    if "CONVERSATION_HISTORY_START" in system_prompt:
        before_history, rest = system_prompt.split("CONVERSATION_HISTORY_START\n", 1)
        history_block, after_history = rest.split("\nCONVERSATION_HISTORY_END", 1)
        system_text = before_history.strip() + "\n" + after_history.strip()
        for turn in history_block.split("TURN_"):
            turn = turn.strip()
            if not turn:
                continue
            if turn.startswith("USER:\n"):
                history_messages.append({"role": "user", "content": turn[6:].strip()})
            elif turn.startswith("ASSISTANT:\n"):
                history_messages.append({"role": "assistant", "content": turn[11:].strip()})

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_text.strip()}]
    messages.extend(history_messages)
    messages.append({"role": "user", "content": user_prompt.strip()})
    return messages