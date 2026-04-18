"""
Full-screen TUI console for llmc, implemented with prompt_toolkit.

[C_LLMC_02_08] / [SP_LLMC_09_03] — TUI integration checklist for the future
full-command-surface PR (when slash-command UI lands in this module):

    1. Read slash commands from ``app.command_registry.by_scope("tui")``;
       do NOT declare a local command table here.
    2. Render ``/help`` text via ``app.command_registry.help_lines("tui")``.
    3. Use ``app.command_registry.get(name)`` for dispatch; never replicate
       the ``_cmd_*`` handlers that live on ``LLMCApplication``.
    4. For argument completion, compose completers via a registry method
       (``completer()`` — TBD when prompt_toolkit wiring is added).
    5. When adding a TUI-only command, create a ``CommandDef`` with
       ``scopes=frozenset({"tui"})`` in ``llmc.commands.build_command_registry``.

Reviewers: if this file grows its own ``if cmd == "help": ...`` chain, that
is a regression — please flag it. The command catalog lives in one place.


Layout:
  ┌──────────────────────────────────────┐
  │  llmc v0.1                           │  ← header (1 line)
  ├──────────────────────────────────────┤
  │                                      │
  │   message feed (scrollable)          │  ← message area
  │                                      │
  ├──────────────────────────────────────┤
  │  model: xxx | context: 1200/8000 …   │  ← statusbar (1 line)
  ├──────────────────────────────────────┤
  │ > _                                  │  ← input (1 line)
  └──────────────────────────────────────┘

Threading model:
  - prompt_toolkit Application runs in a background daemon thread (owns stdin)
  - Main thread runs the REPL and blocks on threading.Event in read_input()
  - _append_* methods are thread-safe (lock + app.invalidate())
"""
from __future__ import annotations

import os
import sys
import threading
from dataclasses import dataclass, field
from typing import Any, Callable

try:
    from prompt_toolkit import Application
    from prompt_toolkit.buffer import Buffer
    from prompt_toolkit.formatted_text import FormattedText, StyleAndTextTuples
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import Layout, HSplit, Window
    from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
    from prompt_toolkit.layout.dimension import D
    from prompt_toolkit.styles import Style
    _PT_AVAILABLE = True
except ImportError:
    _PT_AVAILABLE = False

from llmc import __version__

# ---------------------------------------------------------------------------
# Internal data model
# ---------------------------------------------------------------------------

_TOOL_SHORT_LIMIT = 30   # chars after which tool output is auto-collapsed
_MSG_COLLAPSE_LINES = 60  # lines after which long messages become collapsible


def _snapshot_tty() -> Any:
    """Capture the terminal's current termios attributes, if we're on a TTY.

    Returns an opaque snapshot suitable for ``_restore_tty``, or ``None``
    when stdin is not a TTY (piped I/O, tests) or termios is unavailable
    (non-Unix).
    """
    try:
        import termios
    except ImportError:
        return None
    try:
        if not sys.stdin.isatty():
            return None
        return termios.tcgetattr(sys.stdin.fileno())
    except Exception:
        return None


def _restore_tty(snapshot: Any) -> None:
    """Restore termios attrs, cursor visibility, and leave altscreen.

    Safe to call with ``None`` (no-op). Safe to call multiple times.
    The escape sequences run unconditionally because the user reported the
    terminal becoming unresponsive after exit — the worst case for emitting
    them on a non-affected terminal is a brief cursor blink.
    """
    if snapshot is not None:
        try:
            import termios
            termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, snapshot)
        except Exception:
            pass
    # \x1b[?25h   : show cursor
    # \x1b[?1049l : leave alternate screen buffer
    # \x1b[?1l    : reset DECCKM (cursor-key mode)
    try:
        sys.stdout.write("\x1b[?25h\x1b[?1049l\x1b[?1l")
        sys.stdout.flush()
    except Exception:
        pass


@dataclass
class _Line:
    """One visual line in the feed (before wrapping)."""
    style: str
    text: str
    # If True this line is part of a toggleable block
    block_id: int = -1


@dataclass
class _Block:
    """A collapsible block (tool output or long message section)."""
    block_id: int
    collapsed: bool = True
    # Index range inside _FeedEntry.lines that belongs to this block
    start: int = 0
    end: int = 0
    # One-line summary shown when collapsed
    summary: str = ""


@dataclass
class _FeedEntry:
    """One logical entry in the message feed."""
    entry_id: int
    lines: list[_Line] = field(default_factory=list)
    blocks: list[_Block] = field(default_factory=list)  # collapsible sub-sections


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _term_cols() -> int:
    try:
        return os.get_terminal_size().columns
    except OSError:
        return 80


def _term_rows() -> int:
    try:
        return os.get_terminal_size().lines
    except OSError:
        return 24


def _wrap(text: str, width: int, style: str, block_id: int = -1) -> list[_Line]:
    """Word-wrap *text* to *width* columns, return styled lines."""
    if not width:
        width = 1
    result: list[_Line] = []
    for raw in text.splitlines():
        if not raw:
            result.append(_Line(style, "", block_id))
            continue
        while len(raw) > width:
            result.append(_Line(style, raw[:width], block_id))
            raw = raw[width:]
        result.append(_Line(style, raw, block_id))
    return result


def _separator(line_count: int, token_count: int, width: int) -> _Line:
    info = f" [{line_count} / {token_count}] "
    bar = "─" * max(0, width - len(info))
    return _Line("class:separator", bar + info)


# ---------------------------------------------------------------------------
# Main TUI class
# ---------------------------------------------------------------------------

class TUIConsole:
    """
    Drop-in replacement for TerminalConsole when running in interactive REPL mode.
    Provides a full-screen, scrollable, mouse-aware TUI backed by prompt_toolkit.

    Falls back to plain I/O when prompt_toolkit is unavailable.
    """

    def __init__(self, history_path=None) -> None:
        self._entries: list[_FeedEntry] = []
        self._lock = threading.Lock()
        self._scroll: int = 0          # lines from bottom (0 = at bottom)
        self._status: str = "ready"
        self._entry_counter: int = 0
        self._block_counter: int = 0
        self._expand_all_tools: bool = False  # global toggle for tool blocks
        self._input_buffer: Buffer | None = None
        self._current_input: str = ""
        self._input_ready = threading.Event()
        self._exiting: bool = False
        self._app: Application | None = None
        self._app_thread: threading.Thread | None = None
        # Snapshot of termios attrs taken before the TUI starts, used by
        # stop() as a belt-and-suspenders terminal restore in case
        # prompt_toolkit does not unwind cleanly (e.g. daemon thread killed
        # on process exit before its cleanup handlers run).
        self._saved_tty: Any = _snapshot_tty()

        if _PT_AVAILABLE:
            self._setup_app()
            self._start_app()

    # ------------------------------------------------------------------
    # Internal: layout & key bindings
    # ------------------------------------------------------------------

    def _setup_app(self) -> None:
        kb = KeyBindings()

        @kb.add("c-d")
        def _exit(event) -> None:
            self._exiting = True
            self._current_input = ""
            self._input_ready.set()
            event.app.exit()

        @kb.add("c-j")   # Ctrl+J = insert newline (alternative to Alt+Enter)
        @kb.add("escape", "enter")   # Alt+Enter / Meta+Enter = newline
        def _newline(event) -> None:
            if self._input_buffer:
                self._input_buffer.insert_text("\n")

        @kb.add("enter")  # Enter = submit
        def _submit(event) -> None:
            if self._input_buffer:
                text = self._input_buffer.text
                self._input_buffer.reset()
                self._scroll = 0        # auto-follow to bottom
                self._current_input = text
                self._input_ready.set()

        # Up/Down: NOT bound here — buffer handles cursor movement natively.
        # Use Alt+Up / Alt+Down to scroll the feed without losing input navigation.
        @kb.add("escape", "up")   # Alt+Up
        def _scroll_up(event) -> None:
            self._scroll = min(self._scroll + 1, self._max_scroll())
            event.app.invalidate()

        @kb.add("escape", "down")   # Alt+Down
        def _scroll_down(event) -> None:
            self._scroll = max(0, self._scroll - 1)
            event.app.invalidate()

        @kb.add("pageup")
        def _page_up(event) -> None:
            step = max(1, _term_rows() - 4)
            self._scroll = min(self._scroll + step, self._max_scroll())
            event.app.invalidate()

        @kb.add("pagedown")
        def _page_down(event) -> None:
            step = max(1, _term_rows() - 4)
            self._scroll = max(0, self._scroll - step)
            event.app.invalidate()

        @kb.add("c-f")
        def _follow(event) -> None:
            """Ctrl+F — jump to bottom (follow mode)."""
            self._scroll = 0
            event.app.invalidate()

        @kb.add("c-e")
        def _toggle_tools(event) -> None:
            """Ctrl+E — expand/collapse all tool outputs."""
            self._expand_all_tools = not self._expand_all_tools
            event.app.invalidate()

        @kb.add("<scroll-up>")
        def _mouse_scroll_up(event) -> None:
            self._scroll = min(self._scroll + 3, self._max_scroll())
            event.app.invalidate()

        @kb.add("<scroll-down>")
        def _mouse_scroll_down(event) -> None:
            self._scroll = max(0, self._scroll - 3)
            event.app.invalidate()

        self._input_buffer = Buffer(multiline=True, name="main_input")

        def get_header() -> FormattedText:
            cols = _term_cols()
            title = f" llmc {__version__} "
            pad = " " * max(0, cols - len(title))
            return FormattedText([("class:header", title + pad)])

        def get_status() -> FormattedText:
            cols = _term_cols()
            text = f" {self._status} "
            pad = " " * max(0, cols - len(text))
            return FormattedText([("class:statusbar", text + pad)])

        def get_messages() -> FormattedText:
            return self._render_visible()

        layout = Layout(
            HSplit([
                Window(FormattedTextControl(get_header), height=1),
                Window(
                    FormattedTextControl(get_messages),
                    height=D(min=3),
                    wrap_lines=False,
                ),
                Window(
                    BufferControl(buffer=self._input_buffer),
                    height=D(min=1, max=6, preferred=2),
                    get_line_prefix=lambda _n, _w: "> ",
                ),
                Window(FormattedTextControl(get_status), height=1),
            ])
        )

        style = Style.from_dict({
            "header":        "bg:#1a6db5 white bold",
            "statusbar":     "bg:#333333 #888888",
            "user-msg":      "bold white",
            "user-role":     "bold #00cfff",
            "assistant-msg": "#cccccc",
            "assistant-role": "#77cc77 bold",
            "separator":     "#4a4a4a",
            "tool-header":   "#ffaa00 bold",
            "tool-body":     "#999999",
            "info-msg":      "#666666 italic",
        })

        self._app = Application(
            layout=layout,
            key_bindings=kb,
            style=style,
            mouse_support=True,
            full_screen=True,
        )

    def _start_app(self) -> None:
        def _run() -> None:
            if self._app:
                self._app.run()

        self._app_thread = threading.Thread(target=_run, daemon=True)
        self._app_thread.start()

    # ------------------------------------------------------------------
    # Internal: rendering
    # ------------------------------------------------------------------

    def _flat_lines(self) -> list[_Line]:
        """Flatten all feed entries to a list of display lines, respecting collapse state."""
        cols = _term_cols()
        result: list[_Line] = []

        with self._lock:
            entries = list(self._entries)

        for entry in entries:
            # Build the effective block collapse map
            collapsed: dict[int, bool] = {}
            for blk in entry.blocks:
                # global tool-expand toggle overrides individual block state
                if self._expand_all_tools:
                    collapsed[blk.block_id] = False
                else:
                    collapsed[blk.block_id] = blk.collapsed

            skip_until: int = -1
            i = 0
            while i < len(entry.lines):
                line = entry.lines[i]
                bid = line.block_id
                if bid >= 0 and collapsed.get(bid, False):
                    # Find the block
                    blk_obj = next((b for b in entry.blocks if b.block_id == bid), None)
                    if blk_obj and i == blk_obj.start:
                        # Show collapse placeholder
                        result.append(_Line(
                            "class:tool-header",
                            f"▶ {blk_obj.summary}  [Ctrl+E = expand all]",
                            bid,
                        ))
                        # Skip to end of block
                        i = blk_obj.end
                        continue
                    else:
                        # Middle of block — skip
                        i += 1
                        continue
                # Wrap to terminal width on the fly
                wrapped = _wrap(line.text, cols, line.style, line.block_id)
                result.extend(wrapped)
                i += 1

        return result

    def _max_scroll(self) -> int:
        all_lines = self._flat_lines()
        visible = max(1, _term_rows() - 4)
        return max(0, len(all_lines) - visible)

    def _render_visible(self) -> FormattedText:
        all_lines = self._flat_lines()
        visible_rows = max(1, _term_rows() - 4)
        total = len(all_lines)

        end = total - self._scroll
        start = max(0, end - visible_rows)
        visible = all_lines[start:end]

        parts: StyleAndTextTuples = []
        for ln in visible:
            parts.append((ln.style, ln.text + "\n"))
        # Pad remaining rows
        for _ in range(visible_rows - len(visible)):
            parts.append(("", "\n"))

        return FormattedText(parts)

    # ------------------------------------------------------------------
    # Internal: feed manipulation helpers
    # ------------------------------------------------------------------

    def _next_entry_id(self) -> int:
        self._entry_counter += 1
        return self._entry_counter

    def _next_block_id(self) -> int:
        self._block_counter += 1
        return self._block_counter

    def _push_entry(self, entry: _FeedEntry) -> None:
        with self._lock:
            self._entries.append(entry)
        if self._app:
            self._app.invalidate()

    def _info_entry(self, text: str) -> _FeedEntry:
        cols = _term_cols()
        e = _FeedEntry(entry_id=self._next_entry_id())
        e.lines = _wrap(text, cols, "class:info-msg")
        return e

    # ------------------------------------------------------------------
    # Internal: building message entries
    # ------------------------------------------------------------------

    def _make_user_entry(self, content: str) -> _FeedEntry:
        cols = _term_cols()
        e = _FeedEntry(entry_id=self._next_entry_id())
        e.lines = [_Line("class:user-role", "[you]")]
        e.lines += _wrap(content, cols, "class:user-msg")
        return e

    def _make_assistant_entry(self, content: str, token_count: int) -> _FeedEntry:
        cols = _term_cols()
        e = _FeedEntry(entry_id=self._next_entry_id())
        role_line = _Line("class:assistant-role", "[assistant]")
        body_lines = _wrap(content, cols, "class:assistant-msg")

        # Check if content is long enough to be collapsible
        if len(body_lines) > _MSG_COLLAPSE_LINES:
            bid = self._next_block_id()
            head = body_lines[:10]
            tail = body_lines[10:]
            # Mark tail as collapsible block
            for ln in tail:
                ln.block_id = bid
            blk = _Block(
                block_id=bid,
                collapsed=False,   # long messages start expanded
                start=len(head) + 1,  # +1 for role_line
                end=len(head) + len(tail) + 1,
                summary=f"[assistant] (continued, {len(tail)} more lines)",
            )
            e.lines = [role_line] + head + tail
            e.blocks = [blk]
        else:
            e.lines = [role_line] + body_lines

        line_count = len(body_lines)
        e.lines.append(_separator(line_count, token_count, cols))
        return e

    def _make_tool_entry(self, tool_name: str, arguments: dict, result: object) -> _FeedEntry:
        import json as _json
        cols = _term_cols()
        e = _FeedEntry(entry_id=self._next_entry_id())
        bid = self._next_block_id()

        try:
            args_str = _json.dumps(arguments, ensure_ascii=False)
            result_str = _json.dumps(result, ensure_ascii=False, indent=2)
        except Exception:
            args_str = str(arguments)
            result_str = str(result)

        summary = f"[tool: {tool_name}]  {args_str[:60]}{'…' if len(args_str) > 60 else ''}"
        header_line = _Line("class:tool-header", f"▼ [tool: {tool_name}]")

        body_lines = _wrap(result_str, cols, "class:tool-body", block_id=bid)

        blk = _Block(
            block_id=bid,
            collapsed=True,   # tool outputs auto-collapsed
            start=1,          # index in e.lines (after header)
            end=1 + len(body_lines),
            summary=summary,
        )
        e.lines = [header_line] + body_lines
        e.blocks = [blk]
        return e

    # ------------------------------------------------------------------
    # Public API (mirrors TerminalConsole)
    # ------------------------------------------------------------------

    def read_input(self, prompt: str = "> ") -> str:
        if not _PT_AVAILABLE or self._app is None:
            return input(prompt)
        self._input_ready.clear()
        self._input_ready.wait()
        if self._exiting:
            raise EOFError
        return self._current_input

    def print_status(self, model: str, tokens: int, budget: int) -> None:
        fill_pct = int(tokens / budget * 100) if budget > 0 else 0
        self._status = f"model: {model} | context: {tokens}/{budget} ({fill_pct}%)"
        if self._app:
            self._app.invalidate()

    def print_user_message(self, content: str) -> None:
        """Render the user's message into the feed (call before LLM call)."""
        self._push_entry(self._make_user_entry(content))

    def print_message(self, message) -> None:
        """Render an assistant (or user) Message into the feed."""
        if message.role == "user":
            self._push_entry(self._make_user_entry(message.content))
        else:
            tok = getattr(message, "token_count", 0)
            self._push_entry(self._make_assistant_entry(message.content, tok))

    def print_tool_traces(self, traces: list[dict]) -> None:
        """Render tool call traces (auto-collapsed) into the feed."""
        for trace in traces:
            name = trace.get("tool", "unknown")
            args = trace.get("arguments", {})
            result = trace.get("result", {})
            self._push_entry(self._make_tool_entry(name, args, result))

    def print_history(self, messages, count: int = 6) -> None:
        recent = messages[-count:] if len(messages) > count else messages
        if not recent:
            return
        self._push_entry(self._info_entry(f"─── last {len(recent)} messages ───"))
        cols = _term_cols()
        for msg in recent:
            preview = msg.content[:200] + ("…" if len(msg.content) > 200 else "")
            e = _FeedEntry(entry_id=self._next_entry_id())
            role_style = "class:user-role" if msg.role == "user" else "class:assistant-role"
            e.lines = [_Line(role_style, f"[{msg.role}]")]
            e.lines += _wrap(preview, cols, "class:info-msg")
            self._push_entry(e)
        self._push_entry(self._info_entry("─── end of history ───"))

    def print_info(self, text: str) -> None:
        self._push_entry(self._info_entry(text))

    def spinner(self, text: str = "Thinking..."):
        """Context manager: push *text* into the feed while working."""
        return _SpinnerCtx(self, text)

    def print_context(self, assembly) -> None:
        lines = ["Context layers:"]
        for layer in assembly.layers:
            lines.append(f"  {layer.name}: {layer.token_count} tokens")
        self._push_entry(self._info_entry("\n".join(lines)))

    def confirm_action(
        self,
        prompt: str,
        input_func: Callable[[str], str] = input,
    ) -> tuple[bool, bool, str | None]:
        self._push_entry(self._info_entry(prompt + " [y/n/e/a]:"))
        if self._app:
            self._app.invalidate()
        answer = self.read_input().strip().lower()
        if answer == "a":
            return True, True, None
        if answer == "e":
            self._push_entry(self._info_entry("Edit command:"))
            edited = self.read_input()
            return True, False, edited
        return answer == "y", False, None

    def print_config(self, data: dict) -> None:
        self._push_entry(self._info_entry(str(data)))

    def select_from_list(
        self,
        items: list[str],
        prompt: str = "Select",
        current: str = "",
    ) -> int | None:
        lines = []
        for i, item in enumerate(items, 1):
            marker = " *" if item == current else ""
            lines.append(f"  {i}. {item}{marker}")
        self._push_entry(self._info_entry("\n".join(lines)))
        if self._app:
            self._app.invalidate()
        try:
            raw = self.read_input()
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
        self._push_entry(self._info_entry(f"Invalid choice: {raw}"))
        return None

    def prompt_input(self, prompt: str, allow_empty: bool = False) -> str | None:
        self._push_entry(self._info_entry(prompt))
        if self._app:
            self._app.invalidate()
        try:
            raw = self.read_input()
        except (EOFError, KeyboardInterrupt):
            return None
        value = raw.strip()
        if not value and not allow_empty:
            return None
        return value

    def print_help(self) -> None:
        help_text = "\n".join([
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
            "",
            "TUI keys: Alt+↑/↓ scroll feed, PgUp/PgDn, Ctrl+F = follow bottom, Ctrl+E = toggle tool traces",
            "         Enter = send,  Ctrl+J or Alt+Enter = new line in input",
        ])
        self._push_entry(self._info_entry(help_text))

    def stop(self) -> None:
        """Gracefully shut down the TUI and restore terminal state.

        Called from ``LLMCApplication.repl()`` on every exit path (``/exit``,
        Ctrl-D, Ctrl-C, exception). Without this, the daemon prompt_toolkit
        thread can be killed by process teardown before its own cleanup runs,
        leaving the terminal in altscreen / cbreak / no-echo mode.
        """
        if self._app is not None:
            try:
                self._app.exit()
            except Exception:
                pass
        if self._app_thread is not None and self._app_thread.is_alive():
            # Give prompt_toolkit's own teardown a chance to finish before
            # we force-restore the terminal.
            self._app_thread.join(timeout=2.0)
        # Belt-and-suspenders: even if prompt_toolkit failed to restore,
        # put the tty back the way we found it and leave altscreen.
        _restore_tty(self._saved_tty)


# ---------------------------------------------------------------------------
# Spinner context manager
# ---------------------------------------------------------------------------

class _SpinnerCtx:
    def __init__(self, console: TUIConsole, text: str) -> None:
        self._c = console
        self._text = text
        self._entry_id: int = -1

    def __enter__(self) -> None:
        e = self._c._info_entry(f"⏳ {self._text}")
        self._entry_id = e.entry_id
        self._c._push_entry(e)

    def __exit__(self, *_) -> None:
        # Remove the spinner entry from the feed
        with self._c._lock:
            self._c._entries = [
                en for en in self._c._entries if en.entry_id != self._entry_id
            ]
        if self._c._app:
            self._c._app.invalidate()
