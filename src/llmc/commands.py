"""Command registry — single source of truth for CLI / REPL / TUI commands.

Implements [C_LLMC_02_08] / [SP_LLMC_09_03]. Each CommandDef describes a
command once; every surface (CLI argparse, REPL slash dispatch, TUI menu,
``/help`` rendering, auto-completion) reads the same registry.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Protocol

from llmc.models import CommandOutcome


_NAME_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
_VALID_SCOPES: frozenset[str] = frozenset({"cli", "repl", "tui"})


class DuplicateCommandError(Exception):
    """Raised when a command name or alias collides with an existing one."""


class InvalidScopeError(Exception):
    """Raised when a CommandDef declares an empty or invalid scope set."""


class Completer(Protocol):
    """Duck-typed prompt_toolkit-style completer.

    Only referenced at type-check time; any object with a ``get_completions``
    method compatible with prompt_toolkit is accepted.
    """

    def get_completions(self, document: Any, complete_event: Any) -> Iterable[Any]: ...


# Handler signature shared by every surface. [SP_LLMC_09_03].
Handler = Callable[[list[str]], CommandOutcome]


@dataclass(slots=True)
class CommandDef:
    name: str
    handler: Handler
    help: str
    aliases: tuple[str, ...] = ()
    usage: str = ""
    completer: Completer | None = None
    scopes: frozenset[str] = field(default_factory=lambda: frozenset({"cli", "repl", "tui"}))
    dangerous: bool = False

    def __post_init__(self) -> None:
        if not _NAME_RE.match(self.name):
            raise DuplicateCommandError(
                f"invalid command name {self.name!r}; must match [a-z][a-z0-9_-]*"
            )
        for alias in self.aliases:
            if not _NAME_RE.match(alias):
                raise DuplicateCommandError(
                    f"invalid alias {alias!r} for command {self.name!r}"
                )
        if not self.help or len(self.help) > 120:
            raise DuplicateCommandError(
                f"command {self.name!r}: help must be 1..120 chars"
            )
        if not self.scopes:
            raise InvalidScopeError(
                f"command {self.name!r}: scopes must be non-empty"
            )
        if not self.scopes.issubset(_VALID_SCOPES):
            raise InvalidScopeError(
                f"command {self.name!r}: scopes {set(self.scopes) - _VALID_SCOPES!r} "
                f"not in {sorted(_VALID_SCOPES)!r}"
            )


class CommandRegistry:
    """Ordered store of CommandDef entries with O(1) name/alias lookup.

    [SP_LLMC_09_03] — lookup, by_scope, help_lines, completer composition.
    """

    def __init__(self) -> None:
        self._entries: list[CommandDef] = []
        self._by_key: dict[str, CommandDef] = {}

    def register(self, command: CommandDef) -> CommandDef:
        """Register a command. Raises DuplicateCommandError on collision."""
        keys = (command.name, *command.aliases)
        for key in keys:
            if key in self._by_key:
                existing = self._by_key[key]
                raise DuplicateCommandError(
                    f"command key {key!r} already registered by {existing.name!r}; "
                    f"conflicting registration: {command.name!r}"
                )
        for key in keys:
            self._by_key[key] = command
        self._entries.append(command)
        return command

    def get(self, name_or_alias: str) -> CommandDef | None:
        return self._by_key.get(name_or_alias)

    def by_scope(self, scope: str) -> list[CommandDef]:
        if scope not in _VALID_SCOPES:
            raise InvalidScopeError(f"unknown scope {scope!r}")
        return [cmd for cmd in self._entries if scope in cmd.scopes]

    def help_lines(self, scope: str) -> list[str]:
        """Render plain-text help lines for the given surface.

        Format: ``/{name}[,alias,...] - {help}``. No color/prefix decoration;
        surfaces add their own formatting on top.
        """
        lines: list[str] = []
        for cmd in self.by_scope(scope):
            if cmd.aliases:
                alias_str = ",".join(cmd.aliases)
                lines.append(f"/{cmd.name} [{alias_str}] - {cmd.help}")
            else:
                lines.append(f"/{cmd.name} - {cmd.help}")
        return lines

    def all(self) -> list[CommandDef]:
        return list(self._entries)

    def clear(self) -> None:
        """Test helper: wipe the registry. Not used in production paths."""
        self._entries.clear()
        self._by_key.clear()

    def assert_cli_metadata_matches(self, metadata: Iterable[tuple[str, str]]) -> None:
        """Raise if ``metadata`` diverges from commands carrying scope='cli'.

        Keeps ``CLI_COMMAND_METADATA`` (consumed at argparse time, before the
        app exists) honest against ``build_command_registry`` (authoritative
        at runtime). Called from ``LLMCApplication.__init__`` so a divergence
        is detected at startup, not at first CLI invocation.
        """
        metadata_names = {name for name, _ in metadata}
        registry_names = {cmd.name for cmd in self.by_scope("cli")}
        missing = registry_names - metadata_names
        extra = metadata_names - registry_names
        if missing or extra:
            raise DuplicateCommandError(
                f"CLI metadata out of sync with registry. "
                f"missing={sorted(missing)!r} extra={sorted(extra)!r}"
            )


# Lightweight metadata mirror for CLI subparser construction. Each entry
# corresponds to a CommandDef in ``build_command_registry`` whose ``scopes``
# contain ``"cli"``. cli.py reads this at argparse time (before the app is
# constructed) so that ``--help`` output does not trigger session I/O.
#
# Invariant: every entry here MUST have a matching scope in
# build_command_registry. The consistency is enforced at application startup
# via CommandRegistry.assert_cli_metadata_matches() ([SP_LLMC_09_01]).
CLI_COMMAND_METADATA: tuple[tuple[str, str], ...] = (
    ("models", "list models"),
)


def build_command_registry(app: Any) -> CommandRegistry:
    """Assemble the full CommandDef list for an LLMCApplication instance.

    Single authoring site for every slash / CLI command. ``app`` is typed as
    ``Any`` at runtime to avoid a circular import with ``llmc.app``; the
    expected surface is the ``LLMCApplication`` class — handlers call the
    private ``_cmd_*`` methods on it.

    [SP_LLMC_09_03] — the registry returned is consumed by
    ``LLMCApplication._handle_command`` (scope ``repl``) and by
    ``llmc.cli.build_parser`` (scope ``cli``).
    """
    registry = CommandRegistry()
    registry.register(CommandDef(
        name="help",
        handler=app._cmd_help,
        help="show commands",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="exit",
        handler=app._cmd_exit,
        help="exit the client",
        aliases=("quit",),
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="model",
        handler=app._cmd_model,
        help="interactive provider/model selection, or direct switch",
        usage="/model [provider/model]",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="thinking",
        handler=app._cmd_thinking,
        help="show or override reasoning effort",
        usage="/thinking [level]",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="models",
        handler=app._cmd_models,
        help="list models",
        scopes=frozenset({"cli", "repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="compact",
        handler=app._cmd_compact,
        help="compact current session",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="clear",
        handler=app._cmd_clear,
        help="start a fresh session",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="context",
        handler=app._cmd_context,
        help="show current context layers",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="shell",
        handler=app._cmd_shell,
        help="run a shell command",
        usage="/shell <cmd>",
        scopes=frozenset({"repl", "tui"}),
        dangerous=True,
    ))
    registry.register(CommandDef(
        name="delegate",
        handler=app._cmd_delegate,
        help="run a subagent",
        usage="/delegate <task>",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="delegate-multi",
        handler=app._cmd_delegate_multi,
        help="run multiple subagents in parallel",
        usage="/delegate-multi <task1> | <task2> | ...",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="web",
        handler=app._cmd_web,
        help="run Tavily web search directly",
        usage="/web <query>",
        scopes=frozenset({"repl", "tui"}),
    ))
    registry.register(CommandDef(
        name="status",
        handler=app._cmd_status,
        help="show local system status",
        scopes=frozenset({"repl", "tui"}),
    ))
    return registry
