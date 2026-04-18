from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from llmc.commands import CLI_COMMAND_METADATA, build_command_registry
from llmc.config import AppConfig, get_config_dir, load_config, resolve_model_thinking, save_config
from llmc.console import TerminalConsole
from llmc.context import ContextManager
from llmc.models import CommandOutcome, Message, SubagentTask
from llmc.parser import infer_tags, parse_user_input
from llmc.auth import (
    PROVIDERS,
    authenticate_api_key,
    authenticate_oauth_copilot,
    current_provider_name,
    get_ollama_base_url,
    is_authenticated,
    list_provider_models,
    refresh_copilot_token,
)
from llmc.providers import get_model_context_size, list_available_models, normalize_model_name, parse_structured_response, resolve_provider, setup_env_early
from llmc.storage import SessionStore
from llmc.subagents import format_multi_results, spawn_subagent, spawn_subagents
from llmc.shell import ShellTool
from llmc.tools import ToolRegistry
from llmc.utils import now_utc, slugify


def _format_tool_yaml(tool_name: str, result: dict[str, Any]) -> str:
    """Format a tool result as a YAML code block for the LLM context."""
    try:
        import yaml as _yaml
        body = _yaml.dump({tool_name: result}, default_flow_style=False, allow_unicode=True).rstrip()
    except ImportError:
        body = json.dumps({tool_name: result}, ensure_ascii=False, indent=2)
    return f"```yaml\n{body}\n```"


class LLMCApplication:
    def __init__(self, root_dir: Path, config_path: Path | None = None) -> None:
        self.root_dir = root_dir
        self.config_path = config_path
        self.data_dir = get_config_dir()
        self.config: AppConfig = load_config(config_path)
        setup_env_early(self.config)
        self.console = TerminalConsole(history_path=self.data_dir / ".llmc_history")
        self.store = SessionStore(self.data_dir / "sessions")
        self.context_manager = ContextManager(self.data_dir, self.config)
        self.current_model = normalize_model_name(self.config.general.default_model)
        self._update_token_budget()
        self.active_session = self.store.get_or_create_active_session(slugify(now_utc().replace(":", "-")))
        self.current_role = "main_agent"
        self.current_thinking_override: str | None = None
        self.tool_registry = ToolRegistry.default(root_dir)
        # [C_LLMC_02_08] every surface reads CommandDef entries from this one registry.
        self.command_registry = build_command_registry(self)
        self.command_registry.assert_cli_metadata_matches(CLI_COMMAND_METADATA)

    def run_once(self, raw_input: str, json_mode: bool = False) -> dict[str, object]:
        outcome, payload = self._handle(raw_input, render_output=not json_mode)
        if outcome.should_exit:
            return {"response": outcome.message, "status": "exit"}
        if json_mode:
            return payload
        if outcome.message:
            self.console.print_info(outcome.message)
        if outcome.show_context:
            self.console.print_context(outcome.show_context)
        return payload

    def repl(self) -> int:
        # Switch to the full-screen TUI console for interactive sessions.
        try:
            from llmc.tui import TUIConsole
            self.console = TUIConsole()
        except Exception:
            pass  # fall back to TerminalConsole

        # try/finally so terminal state is restored on EVERY exit path
        # (Ctrl-D, Ctrl-C, /exit command, uncaught exception). Without this,
        # the TUI's daemon thread is killed mid-flight and leaves the tty
        # in altscreen / cbreak / no-echo mode.
        try:
            first_loop = True
            while True:
                messages = self.store.load_messages(self.active_session)
                last_assembly = self.context_manager.assemble_context(messages, ["#general"], self.current_model)
                self.console.print_status(self.current_model, last_assembly.total_tokens, self.config.general.token_budget)
                if first_loop and messages:
                    self.console.print_history(messages)
                    first_loop = False
                elif first_loop:
                    first_loop = False
                try:
                    raw_input = self.console.read_input("> ")
                except (EOFError, KeyboardInterrupt):
                    return 0
                outcome, _ = self._handle(raw_input)
                if outcome.message:
                    self.console.print_info(outcome.message)
                if outcome.show_context:
                    self.console.print_context(outcome.show_context)
                if outcome.should_exit:
                    return 0
        finally:
            stop = getattr(self.console, "stop", None)
            if callable(stop):
                try:
                    stop()
                except Exception:
                    pass

    def _handle(self, raw_input: str, render_output: bool = True) -> tuple[CommandOutcome, dict[str, object]]:
        parsed = parse_user_input(raw_input)
        if parsed.is_slash_command:
            return self._handle_command(parsed.command_name, parsed.command_args), {"response": ""}

        user_content = self._expand_file_refs(parsed.text, parsed.file_refs)

        # Show user message in the TUI feed immediately, before the LLM call.
        if render_output and hasattr(self.console, "print_user_message"):
            self.console.print_user_message(user_content)

        preflight_context, preflight_traces = self._collect_preflight_tool_context(parsed.text)
        # Tool Context is only for the current prompt, not persisted in session history
        prompt_content = user_content
        if preflight_context:
            prompt_content = f"{user_content}\n\n## Tool Context\n\n{preflight_context}" if user_content else preflight_context
        messages = self.store.load_messages(self.active_session)
        current_tags = infer_tags(parsed.text, parsed.file_refs)
        assembly = self.context_manager.assemble_context(messages, current_tags, self.current_model, user_text=parsed.text)
        prompt = self._build_prompt(assembly.to_prompt(), prompt_content)
        self._save_llm_context(prompt)
        provider = resolve_provider(self.config, self.current_model)
        tools_for_request = [] if preflight_traces else self.tool_registry.schemas()
        try:
            with self.console.spinner("Thinking..."):
                provider_result = provider.complete(
                    prompt,
                    self.current_model,
                    tools=tools_for_request,
                    tool_executor=self.tool_registry.execute,
                    thinking=self.current_thinking,
                )
        except Exception as exc:
            error_msg = f"Provider error ({self.current_model}): {exc}"
            return CommandOutcome(message=error_msg), {"response": "", "error": str(exc)}
        self._save_llm_context(prompt, provider_result.content)
        structured = parse_structured_response(provider_result.content, parsed.text, parsed.file_refs)

        user_message = Message(role="user", content=user_content, meta=structured.user_meta)
        assistant_message = Message(role="assistant", content=structured.response, meta=structured.assistant_meta)
        self.store.append(self.active_session, user_message)
        self.store.append(self.active_session, assistant_message)
        self.context_manager.update_contexts(assistant_message, current_tags)
        if render_output:
            all_traces = preflight_traces + provider_result.tool_traces
            if all_traces and hasattr(self.console, "print_tool_traces"):
                self.console.print_tool_traces(all_traces)
            self.console.print_message(assistant_message)
        updated_context = self.context_manager.assemble_context(self.store.load_messages(self.active_session), current_tags, self.current_model, user_text=parsed.text)

        payload = {
            "response": assistant_message.content,
            "user_meta": user_message.meta.to_dict(),
            "assistant_meta": assistant_message.meta.to_dict(),
            "session_id": self.active_session.session_id,
            "model": provider_result.model,
            "thinking": provider_result.thinking,
            "tool_traces": preflight_traces + provider_result.tool_traces,
        }
        return CommandOutcome(), payload

    def _handle_command(self, command_name: str, args: list[str]) -> CommandOutcome:
        # [C_LLMC_02_08] — every slash command goes through the registry;
        # no inline if/elif branches. Unknown-command fallback preserved.
        command = self.command_registry.get(command_name)
        if command is None:
            return CommandOutcome(message=f"Unknown command: /{command_name}")
        return command.handler(args)

    # ---- Command handlers (registered via build_command_registry) ---------

    def _cmd_help(self, args: list[str]) -> CommandOutcome:
        self.console.print_help(self.command_registry)
        return CommandOutcome()

    def _cmd_exit(self, args: list[str]) -> CommandOutcome:
        return CommandOutcome(should_exit=True, message="Bye")

    def _cmd_model(self, args: list[str]) -> CommandOutcome:
        if args:
            self.current_model = normalize_model_name(args[0])
            self._update_token_budget()
            self._persist_model_choice()
            return CommandOutcome(message=f"Active model: {self.current_model} (context: {self.config.general.token_budget})")
        return self._interactive_model_select()

    def _cmd_thinking(self, args: list[str]) -> CommandOutcome:
        if not args:
            return CommandOutcome(message=f"Active thinking: {self.current_thinking}")
        self.current_thinking_override = args[0].strip().lower()
        return CommandOutcome(message=f"Thinking set to: {self.current_thinking}")

    def _cmd_models(self, args: list[str]) -> CommandOutcome:
        models = list_available_models(self.config, self.current_model)
        return CommandOutcome(message="\n".join(models))

    def _cmd_compact(self, args: list[str]) -> CommandOutcome:
        messages = self.store.compact(self.active_session)
        context = self.context_manager.assemble_context(messages, ["#context"], self.current_model)
        return CommandOutcome(message="Session compacted", show_context=context)

    def _cmd_clear(self, args: list[str]) -> CommandOutcome:
        self.active_session = self.store.create_session(slugify(now_utc().replace(":", "-")))
        return CommandOutcome(message=f"Started new session: {self.active_session.session_id}")

    def _cmd_context(self, args: list[str]) -> CommandOutcome:
        messages = self.store.load_messages(self.active_session)
        context = self.context_manager.assemble_context(messages, ["#context"], self.current_model)
        return CommandOutcome(show_context=context)

    def _cmd_shell(self, args: list[str]) -> CommandOutcome:
        if not args:
            return CommandOutcome(message="Usage: /shell <cmd>")
        command = " ".join(args)
        if not self.config.tools.auto_approve:
            approved, allow_all, edited = self.console.confirm_action(f"Run command: {command}")
            if not approved:
                return CommandOutcome(message="Shell command rejected")
            if allow_all:
                self.config.tools.auto_approve = True
            if edited is not None:
                command = edited
        shell = ShellTool(self.root_dir, self.config.tools.shell_timeout, self.config.tools.output_max_lines)
        result = shell.run(command)
        body = result.stdout or result.stderr or "(no output)"
        return CommandOutcome(message=f"exit_code={result.exit_code}\n{body}")

    def _cmd_delegate(self, args: list[str]) -> CommandOutcome:
        if not args:
            return CommandOutcome(message="Usage: /delegate <task>")
        task = " ".join(args)
        response = spawn_subagent(self.data_dir, task, infer_tags(task), provider=self.current_model)
        return CommandOutcome(message=response)

    def _cmd_delegate_multi(self, args: list[str]) -> CommandOutcome:
        if not args:
            return CommandOutcome(message="Usage: /delegate-multi <task1> | <task2> | ...")
        raw_tasks = " ".join(args).split("|")
        tasks = [
            SubagentTask(description=t.strip(), tags=infer_tags(t.strip()), provider=self.current_model)
            for t in raw_tasks if t.strip()
        ]
        if not tasks:
            return CommandOutcome(message="No tasks specified")
        results = spawn_subagents(self.data_dir, tasks, max_workers=4)
        return CommandOutcome(message=format_multi_results(results))

    def _cmd_web(self, args: list[str]) -> CommandOutcome:
        if not args:
            return CommandOutcome(message="Usage: /web <query>")
        # [R_ARCH_07] honor tool default (1 result). If the user wants more,
        # they can call the tool from LLM context where the schema guides usage.
        result = self.tool_registry.execute("web_search_tavily", {"query": " ".join(args)})
        return CommandOutcome(message=json.dumps(result, ensure_ascii=False, indent=2))

    def _cmd_status(self, args: list[str]) -> CommandOutcome:
        result = self.tool_registry.execute("system_status", {"scope": "full"})
        return CommandOutcome(message=json.dumps(result, ensure_ascii=False, indent=2))

    def _interactive_model_select(self) -> CommandOutcome:
        """Interactive provider and model selection flow."""
        cur_provider = current_provider_name(self.current_model)

        # Step 1: Select provider
        provider_labels = []
        for p in PROVIDERS:
            label = p.label()
            if p.name == cur_provider:
                label += " (current)"
            if is_authenticated(p):
                label += " [ok]"
            provider_labels.append(label)

        self.console.print_info("Select provider:")
        idx = self.console.select_from_list(provider_labels, prompt="Provider")
        if idx is None:
            return CommandOutcome(message="Cancelled")

        provider = PROVIDERS[idx]

        # Step 2: Authenticate if needed
        auth_outcome = self._ensure_provider_auth(provider)
        if auth_outcome is not None:
            return auth_outcome

        # Step 3: Ollama — offer base_url change
        if provider.name == "ollama":
            current_url = get_ollama_base_url(self.config.providers)
            self.console.print_info(f"Ollama server: {current_url}")
            new_url = self.console.prompt_input("New URL (Enter to keep): ", allow_empty=True)
            if new_url:
                self.config.providers.setdefault("ollama", {})["base_url"] = new_url

        # Step 4: List and select model
        self.console.print_info(f"Loading models for {provider.label()}...")
        models = list_provider_models(provider, self.config.providers)
        if not models:
            return CommandOutcome(message=f"No models available for {provider.label()}")

        self.console.print_info("Select model:")
        cur_model_short = self.current_model.removeprefix(provider.prefix)
        model_idx = self.console.select_from_list(models, prompt="Model", current=cur_model_short)
        if model_idx is None:
            return CommandOutcome(message="Cancelled")

        selected = models[model_idx]
        full_model = f"{provider.prefix}{selected}" if "/" not in selected else selected
        self.current_model = normalize_model_name(full_model)
        self._update_token_budget()
        self._persist_model_choice()
        return CommandOutcome(message=f"Active model: {self.current_model} (context: {self.config.general.token_budget})")

    def _ensure_provider_auth(self, provider) -> CommandOutcome | None:
        """Run authentication for a provider. Returns CommandOutcome on failure, None on success."""
        if provider.auth_type == "none":
            return None

        if provider.auth_type == "api_key":
            if is_authenticated(provider):
                self.console.print_info(f"{provider.label()} API key: configured")
                return None
            self.console.print_info(f"{provider.label()} requires an API key.")
            key = self.console.prompt_input(f"Enter {provider.label()} API key: ")
            if not key:
                return CommandOutcome(message="Cancelled — no API key provided")
            authenticate_api_key(provider, key)
            self.console.print_info("API key saved.")
            return None

        if provider.auth_type == "oauth":
            if is_authenticated(provider):
                self.console.print_info(f"{provider.label()} OAuth: authenticated")
                return None
            self.console.print_info(f"{provider.label()} requires OAuth authorization.")
            ok, msg = authenticate_oauth_copilot(print_fn=self.console.print_info)
            if not ok:
                return CommandOutcome(message=f"Auth failed: {msg}")
            self.console.print_info(msg)
            return None

        return None

    def _update_token_budget(self) -> None:
        """Set token_budget from the current model's context window size."""
        self.config.general.token_budget = get_model_context_size(
            self.current_model, default=self.config.general.token_budget,
        )

    def _save_llm_context(self, prompt: str, response: str = "") -> None:
        """Save the full LLM context and response to sessions/llm_context.md for analysis."""
        context_path = self.data_dir / "sessions" / "llm_context.md"
        try:
            content = prompt
            if response:
                content += "\n\n---\n\n## LLM Response\n\n" + response
            context_path.write_text(content, encoding="utf-8")
        except Exception:
            pass

    def _persist_model_choice(self) -> None:
        """Save the current model as default in config.yaml."""
        self.config.general.default_model = self.current_model
        save_config(self.config, self.config_path)

    def _expand_file_refs(self, text: str, file_refs: list[str]) -> str:
        if not file_refs:
            return text
        chunks = [text] if text else []
        for ref in file_refs:
            path = (self.root_dir / ref).resolve() if not Path(ref).is_absolute() else Path(ref)
            if path.is_dir():
                listing = "\n".join(sorted(child.name for child in path.iterdir()))
                chunks.append(f"### Directory: `{ref}`\n\n```\n{listing}\n```")
                continue
            if path.exists():
                content = path.read_text(encoding="utf-8", errors="replace")
                ext = path.suffix.lstrip(".")
                chunks.append(f"### File: `{ref}`\n\n```{ext}\n{content}\n```")
            else:
                chunks.append(f"### Missing: `{ref}`\n\nFile not found")
        return "\n\n".join(chunks)

    def _build_prompt(self, context_prompt: str, user_content: str) -> str:
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc).astimezone()
        current_date = now.strftime("%Y-%m-%d %H:%M %Z (%A)")
        meta_block = f"\n## Metadata\n\n- **current_datetime:** {current_date}\n"
        return (
            f"{context_prompt}\n\n"
            "## Instructions\n\n"
            "Return only JSON with `user_meta`, `assistant_meta`, `response`.\n\n"
            "`user_meta` and `assistant_meta` must contain:\n"
            "- `tags`: list of semantic hashtags\n"
            "- `summary`: concise semantic essence of the message (NOT a description like "
            '"this message is about X", but the core meaning itself, e.g. '
            '"Python decorators wrap functions to add behavior without modifying source code")\n'
            "- `scores`: content evaluation object:\n"
            "  - `value` (REQUIRED, 0.0–1.0): overall message relevance/usefulness\n"
            "  - Optional detailed fields (include ONLY those relevant to this specific message):\n"
            "    Quality: `credibility`, `completeness`, `timeliness`, `accuracy`\n"
            "    Presentation: `objectivity`, `conciseness`, `clarity`, `structure`\n"
            "    Impact: `significance`, `urgency`, `originality`, `contextuality`\n"
            "    Ethics: `bias_free`, `anti_clickbait`, `practical_utility`\n"
            "    Verification: `authority`, `verifiability`\n"
            "  - For low-value messages (greetings, acknowledgments): just `{\"value\": 0.1}` is enough\n"
            "- `context`: context label (e.g. \"project:default\")\n"
            "- `tag_scores`: dict mapping each tag to relevance score (0.0–1.0)\n\n"
            "Use the available built-in tools when the user asks for fresh web information or local system status.\n\n"
            f"**Available tools:** {', '.join(self.tool_registry.names())}\n"
            f"{meta_block}\n"
            f"## User Message\n\n{user_content}"
        )

    def _collect_preflight_tool_context(self, user_text: str) -> tuple[str, list[dict[str, object]]]:
        lowered = user_text.lower()
        traces: list[dict[str, object]] = []
        blocks: list[str] = []
        if any(keyword in lowered for keyword in [
            "weather", "forecast", "news", "currency", "uah", "usd", "eur",
            "погода", "прогноз", "новини", "валюта", "курс",
        ]):
            web_args = {
                "query": user_text,
                "topic": "news" if any(w in lowered for w in ["news", "новини"]) else "general",
                "max_results": 5,
            }
            web_result = self.tool_registry.execute("web_search_tavily", web_args)
            traces.append({"tool": "web_search_tavily", "arguments": web_args, "result": web_result, "mode": "preflight"})
            blocks.append(_format_tool_yaml("web_search_tavily", web_result))
        if any(keyword in lowered for keyword in [
            "cpu", "ram", "storage", "hardware", "system", "equipment",
            "пам'ять", "памят", "диск", "процесор", "навантаження", "ресурс",
            "система", "обладнання", "memory", "load",
        ]):
            status_args = {"scope": "full"}
            status_result = self.tool_registry.execute("system_status", status_args)
            traces.append({"tool": "system_status", "arguments": status_args, "result": status_result, "mode": "preflight"})
            blocks.append(_format_tool_yaml("system_status", status_result))
        if any(keyword in lowered for keyword in [
            "process", "processes", "top", "htop",
            "процес", "процеси",
        ]):
            shell_args = {"command": "ps aux --sort=-%mem | head -20"}
            shell_result = self.tool_registry.execute("shell_execute", shell_args)
            traces.append({"tool": "shell_execute", "arguments": shell_args, "result": shell_result, "mode": "preflight"})
            blocks.append(_format_tool_yaml("shell_execute", shell_result))
        if any(keyword in lowered for keyword in [
            "date", "time", "today", "now", "clock",
            "дата", "час", "сьогодні", "зараз", "який день", "котра година",
        ]):
            dt_result = self.tool_registry.execute("current_datetime", {})
            traces.append({"tool": "current_datetime", "arguments": {}, "result": dt_result, "mode": "preflight"})
            blocks.append(_format_tool_yaml("current_datetime", dt_result))
        return "\n\n".join(blocks), traces

    def config_snapshot(self) -> dict[str, object]:
        return self.config.to_dict()

    def help_snapshot(self) -> dict[str, str]:
        return {
            "commands": "/help /model /thinking /models /compact /clear /context /shell /web /status /delegate /exit",
            "session": self.active_session.session_id,
            "model": self.current_model,
        }

    @property
    def current_thinking(self) -> str:
        if self.current_thinking_override is not None:
            return self.current_thinking_override
        return resolve_model_thinking(self.config, self.current_model)