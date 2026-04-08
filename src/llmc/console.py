from __future__ import annotations

import atexit
import readline
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from llmc.models import ContextAssembly, Message

try:
    from rich.console import Console
    from rich.markdown import Markdown
    from rich.panel import Panel
    from rich.status import Status
    from rich.table import Table
except ImportError:
    Console = None
    Markdown = None
    Panel = None
    Status = None
    Table = None


class _NoOpContext:
    def __enter__(self) -> None:
        return None

    def __exit__(self, *args: object) -> None:
        pass


class TerminalConsole:
    def __init__(self, history_path: Path | None = None) -> None:
        self._console = Console() if Console is not None else None
        self._history_path = history_path
        self._init_readline()

    def _init_readline(self) -> None:
        readline.parse_and_bind("tab: complete")
        readline.set_completer_delims(" \t\n")
        if self._history_path:
            try:
                readline.read_history_file(self._history_path)
            except FileNotFoundError:
                pass
            atexit.register(self._save_history)

    def _save_history(self) -> None:
        if self._history_path:
            self._history_path.parent.mkdir(parents=True, exist_ok=True)
            readline.write_history_file(self._history_path)

    def read_input(self, prompt: str = "> ") -> str:
        return input(prompt)

    def print_header(self, model: str, session_id: str, tokens: int, budget: int) -> None:
        text = f"llmc v0.1 | model: {model} | session: {session_id} | tokens: {tokens}/{budget}"
        if self._console and Panel:
            self._console.print(Panel(text, title="llmc"))
            return
        print(text)

    def print_message(self, message: Message) -> None:
        heading = f"[{message.role}]"
        if self._console and Markdown:
            self._console.print(Panel(Markdown(message.content), title=heading))
            meta_line = f"tags: {' '.join(message.meta.tags)} | importance: {message.meta.importance:.2f} | tokens: {message.token_count}"
            self._console.print(meta_line)
            return
        print(heading)
        print(message.content)
        print(f"tags: {' '.join(message.meta.tags)} | importance: {message.meta.importance:.2f} | tokens: {message.token_count}")

    def spinner(self, text: str = "Thinking..."):
        if self._console and Status:
            return self._console.status(text, spinner="dots")
        return _NoOpContext()

    def print_history(self, messages: list[Message], count: int = 6) -> None:
        recent = messages[-count:] if len(messages) > count else messages
        if not recent:
            return
        if self._console:
            self._console.print(f"[dim]--- last {len(recent)} messages ---[/dim]")
        else:
            print(f"--- last {len(recent)} messages ---")
        for msg in recent:
            role_label = f"[{msg.role}]"
            content_preview = msg.content[:200]
            if len(msg.content) > 200:
                content_preview += "..."
            if self._console and Panel and Markdown:
                self._console.print(Panel(Markdown(content_preview), title=role_label, border_style="dim"))
            else:
                print(f"{role_label} {content_preview}")
        if self._console:
            self._console.print("[dim]--- end of history ---[/dim]")
        else:
            print("--- end of history ---")

    def print_info(self, text: str) -> None:
        if self._console:
            self._console.print(text)
            return
        print(text)

    def print_context(self, assembly: ContextAssembly) -> None:
        if self._console and Table:
            table = Table(title="Context")
            table.add_column("Layer")
            table.add_column("Budget %")
            table.add_column("Tokens")
            for layer in assembly.layers:
                table.add_row(layer.name, str(layer.budget_pct), str(layer.token_count))
            self._console.print(table)
            return
        for layer in assembly.layers:
            print(f"{layer.name}: {layer.budget_pct}% -> {layer.token_count} tokens")

    def confirm_action(self, prompt: str, input_func: Callable[[str], str] = input) -> tuple[bool, bool, str | None]:
        answer = input_func(f"{prompt} [y/n/e/a]: ").strip().lower()
        if answer == "a":
            return True, True, None
        if answer == "e":
            edited = input_func("Edit command: ")
            return True, False, edited
        return answer == "y", False, None

    def print_config(self, data: dict) -> None:
        if self._console:
            self._console.print(data)
            return
        print(data)

    def select_from_list(self, items: list[str], prompt: str = "Select", current: str = "") -> int | None:
        """Show a numbered list and return the 0-based index, or None on cancel."""
        for i, item in enumerate(items, 1):
            marker = " *" if item == current else ""
            self.print_info(f"  {i}. {item}{marker}")
        try:
            raw = self.read_input(f"{prompt} [1-{len(items)}, q=cancel]: ")
        except (EOFError, KeyboardInterrupt):
            return None
        raw = raw.strip().lower()
        if raw in ("q", "quit", "cancel", ""):
            return None
        try:
            idx = int(raw) - 1
            if 0 <= idx < len(items):
                return idx
        except ValueError:
            pass
        self.print_info(f"Invalid choice: {raw}")
        return None

    def prompt_input(self, prompt: str, allow_empty: bool = False) -> str | None:
        """Prompt user for a text value. Returns None on cancel/empty (if not allowed)."""
        try:
            raw = self.read_input(prompt)
        except (EOFError, KeyboardInterrupt):
            return None
        value = raw.strip()
        if not value and not allow_empty:
            return None
        return value

    def print_help(self) -> None:
        help_text = "\n".join(
            [
                "/help - show commands",
                "/model [name] - interactive provider/model selection, or direct switch",
                "/thinking [level] - show or override reasoning effort",
                "/models - list models",
                "/compact - compact current session",
                "/clear - start a fresh session",
                "/context - show current context layers",
                "/shell <cmd> - run a shell command",
                "/web <query> - run Tavily web search directly",
                "/status - show local system status",
                "/delegate <task> - run a subagent",
                "/exit - exit the client",
            ]
        )
        self.print_info(help_text)