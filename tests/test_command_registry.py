from __future__ import annotations

import unittest

from llmc.commands import (
    CommandDef,
    CommandRegistry,
    DuplicateCommandError,
    InvalidScopeError,
)
from llmc.models import CommandOutcome


def _noop_handler(_args: list[str]) -> CommandOutcome:
    return CommandOutcome()


class CommandDefValidationTests(unittest.TestCase):
    """[SP_LLMC_09_03] — CommandDef field invariants."""

    def test_name_must_match_regex(self) -> None:
        with self.assertRaises(DuplicateCommandError):
            CommandDef(name="Bad!Name", handler=_noop_handler, help="x")

    def test_help_cannot_be_empty(self) -> None:
        with self.assertRaises(DuplicateCommandError):
            CommandDef(name="ok", handler=_noop_handler, help="")

    def test_help_cannot_exceed_120_chars(self) -> None:
        with self.assertRaises(DuplicateCommandError):
            CommandDef(name="ok", handler=_noop_handler, help="x" * 121)

    def test_scopes_cannot_be_empty(self) -> None:
        with self.assertRaises(InvalidScopeError):
            CommandDef(
                name="ok", handler=_noop_handler, help="x",
                scopes=frozenset(),
            )

    def test_unknown_scope_rejected(self) -> None:
        with self.assertRaises(InvalidScopeError):
            CommandDef(
                name="ok", handler=_noop_handler, help="x",
                scopes=frozenset({"bogus"}),
            )


class CommandRegistryLookupTests(unittest.TestCase):
    """[SP_LLMC_09_03] — registration, get, aliases, scope filtering."""

    def _make_cmd(self, name: str, **kwargs: object) -> CommandDef:
        defaults: dict[str, object] = dict(handler=_noop_handler, help=f"help for {name}")
        defaults.update(kwargs)
        return CommandDef(name=name, **defaults)  # type: ignore[arg-type]

    def test_register_and_get_by_name(self) -> None:
        reg = CommandRegistry()
        cmd = self._make_cmd("alpha")
        reg.register(cmd)
        self.assertIs(reg.get("alpha"), cmd)

    def test_get_by_alias(self) -> None:
        reg = CommandRegistry()
        cmd = self._make_cmd("alpha", aliases=("a", "al"))
        reg.register(cmd)
        self.assertIs(reg.get("a"), cmd)
        self.assertIs(reg.get("al"), cmd)

    def test_unknown_command_returns_none(self) -> None:
        reg = CommandRegistry()
        self.assertIsNone(reg.get("nope"))

    def test_by_scope_filters_correctly(self) -> None:
        reg = CommandRegistry()
        repl_only = self._make_cmd("r", scopes=frozenset({"repl"}))
        cli_only = self._make_cmd("c", scopes=frozenset({"cli"}))
        both = self._make_cmd("b", scopes=frozenset({"cli", "repl"}))
        reg.register(repl_only)
        reg.register(cli_only)
        reg.register(both)
        self.assertEqual({c.name for c in reg.by_scope("repl")}, {"r", "b"})
        self.assertEqual({c.name for c in reg.by_scope("cli")}, {"c", "b"})
        self.assertEqual({c.name for c in reg.by_scope("tui")}, set())

    def test_by_scope_rejects_unknown_scope(self) -> None:
        reg = CommandRegistry()
        with self.assertRaises(InvalidScopeError):
            reg.by_scope("bogus")

    def test_duplicate_name_rejected(self) -> None:
        reg = CommandRegistry()
        reg.register(self._make_cmd("dup"))
        with self.assertRaises(DuplicateCommandError):
            reg.register(self._make_cmd("dup"))

    def test_alias_collides_with_name(self) -> None:
        reg = CommandRegistry()
        reg.register(self._make_cmd("alpha"))
        with self.assertRaises(DuplicateCommandError):
            reg.register(self._make_cmd("beta", aliases=("alpha",)))

    def test_alias_collides_with_another_alias(self) -> None:
        reg = CommandRegistry()
        reg.register(self._make_cmd("alpha", aliases=("a",)))
        with self.assertRaises(DuplicateCommandError):
            reg.register(self._make_cmd("beta", aliases=("a",)))


class CommandRegistryHelpLinesTests(unittest.TestCase):
    """[SP_LLMC_09_03] — help_lines rendering."""

    def test_help_line_without_aliases(self) -> None:
        reg = CommandRegistry()
        reg.register(CommandDef(
            name="clear", handler=_noop_handler, help="start a fresh session",
            scopes=frozenset({"repl"}),
        ))
        lines = reg.help_lines("repl")
        self.assertEqual(lines, ["/clear - start a fresh session"])

    def test_help_line_with_aliases(self) -> None:
        reg = CommandRegistry()
        reg.register(CommandDef(
            name="exit", handler=_noop_handler, help="exit the client",
            aliases=("quit",), scopes=frozenset({"repl"}),
        ))
        lines = reg.help_lines("repl")
        self.assertEqual(lines, ["/exit [quit] - exit the client"])

    def test_help_lines_filter_by_scope(self) -> None:
        reg = CommandRegistry()
        reg.register(CommandDef(
            name="repl_only", handler=_noop_handler, help="r", scopes=frozenset({"repl"}),
        ))
        reg.register(CommandDef(
            name="cli_only", handler=_noop_handler, help="c", scopes=frozenset({"cli"}),
        ))
        self.assertEqual(reg.help_lines("repl"), ["/repl_only - r"])
        self.assertEqual(reg.help_lines("cli"), ["/cli_only - c"])


class CliMetadataConsistencyTests(unittest.TestCase):
    """[SP_LLMC_09_01] — CLI_COMMAND_METADATA must match registry scope='cli'."""

    def test_assert_raises_on_missing_entry(self) -> None:
        reg = CommandRegistry()
        reg.register(CommandDef(
            name="foo", handler=_noop_handler, help="x",
            scopes=frozenset({"cli"}),
        ))
        with self.assertRaises(DuplicateCommandError):
            reg.assert_cli_metadata_matches([])

    def test_assert_raises_on_extra_entry(self) -> None:
        reg = CommandRegistry()
        with self.assertRaises(DuplicateCommandError):
            reg.assert_cli_metadata_matches([("phantom", "not in registry")])

    def test_assert_passes_on_exact_match(self) -> None:
        reg = CommandRegistry()
        reg.register(CommandDef(
            name="foo", handler=_noop_handler, help="x",
            scopes=frozenset({"cli"}),
        ))
        reg.assert_cli_metadata_matches([("foo", "ignored help")])  # no raise


if __name__ == "__main__":
    unittest.main()
