"""Terminal cleanup on TUI exit.

These tests cover the defensive paths added when `llmc.sh` was reported to
leave the terminal unresponsive after exit. They cannot drive a real TUI
(pytest has no controlling TTY), but they verify that the helpers degrade
cleanly when termios is unavailable or stdin is not a TTY — which is exactly
the path that was previously crashing silently.
"""

from __future__ import annotations

import io
import sys
import unittest
from unittest.mock import patch

from llmc.tui import _restore_tty, _snapshot_tty


class SnapshotTtyTests(unittest.TestCase):
    def test_snapshot_returns_none_when_stdin_is_not_a_tty(self) -> None:
        # Pytest captures stdout/stderr and normally stdin is not a TTY.
        # The snapshot must gracefully return None so construction never raises.
        with patch("sys.stdin", io.StringIO("")):
            self.assertIsNone(_snapshot_tty())

    def test_snapshot_returns_none_when_termios_import_fails(self) -> None:
        import builtins
        original_import = builtins.__import__

        def fake_import(name, *args, **kwargs):  # type: ignore[no-untyped-def]
            if name == "termios":
                raise ImportError("no termios on this platform")
            return original_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=fake_import):
            self.assertIsNone(_snapshot_tty())


class RestoreTtyTests(unittest.TestCase):
    def test_restore_none_snapshot_is_noop(self) -> None:
        # Even without a snapshot we still emit escape sequences to reset
        # cursor + altscreen. Must not raise under any circumstance.
        buf = io.StringIO()
        with patch("sys.stdout", buf):
            _restore_tty(None)
        self.assertIn("\x1b[?25h", buf.getvalue())   # show cursor
        self.assertIn("\x1b[?1049l", buf.getvalue())  # leave altscreen

    def test_restore_survives_broken_stdout(self) -> None:
        class _BrokenStdout:
            def write(self, *_args, **_kwargs):  # type: ignore[no-untyped-def]
                raise IOError("pipe closed")

            def flush(self):  # type: ignore[no-untyped-def]
                raise IOError("pipe closed")

        with patch("sys.stdout", _BrokenStdout()):
            # No assertion needed — the test passes if no exception escapes.
            _restore_tty(None)


if __name__ == "__main__":
    unittest.main()
