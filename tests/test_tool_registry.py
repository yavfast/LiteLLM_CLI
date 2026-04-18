from __future__ import annotations

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from llmc.config import load_config
from llmc.tools import ToolRegistry
from llmc.tools._registry import (
    BuiltinTool,
    DuplicateToolError,
    RuntimeContext,
    ToolRegistrationError,
    _Registrations,
    register_tool,
)


class _FakeTool:
    def __init__(self, name: str = "fake") -> None:
        self.name = name

    def schema(self) -> dict[str, Any]:
        return {"type": "function", "function": {"name": self.name, "parameters": {"type": "object"}}}

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {"ok": True, "args": arguments}


class ToolRegistryAutoDiscoveryTests(unittest.TestCase):
    """[SP_LLMC_06_07] — default registry is built via pkgutil.walk_packages."""

    def test_builtin_tools_are_all_present(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            registry = ToolRegistry.default(Path(tmp_dir))
        names = set(registry.names())
        self.assertEqual(
            names,
            {"current_datetime", "shell_execute", "system_status", "web_search_tavily"},
        )

    def test_discovery_is_deterministic_across_calls(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            first = ToolRegistry.default(Path(tmp_dir)).names()
            second = ToolRegistry.default(Path(tmp_dir)).names()
        self.assertEqual(first, second)

    def test_underscore_modules_are_skipped(self) -> None:
        # _registry.py is an internal module and must not appear as a tool.
        with TemporaryDirectory() as tmp_dir:
            registry = ToolRegistry.default(Path(tmp_dir))
        self.assertNotIn("_registry", registry.names())


class ToolRegistryBuildTests(unittest.TestCase):
    """[SP_LLMC_06_01] — registry builds from registered factories."""

    def test_idempotent_flag_exposed_via_is_idempotent(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            registry = ToolRegistry.default(Path(tmp_dir))
        # Per spec and provider dedup whitelist.
        self.assertTrue(registry.is_idempotent("current_datetime"))
        self.assertTrue(registry.is_idempotent("system_status"))
        self.assertTrue(registry.is_idempotent("web_search_tavily"))
        self.assertFalse(registry.is_idempotent("shell_execute"))

    def test_execute_unknown_tool_returns_soft_error(self) -> None:
        # [SP_LLMC_06_01] Errors table — UnknownToolError is a soft error: a
        # dict with ok=False, not an exception.
        with TemporaryDirectory() as tmp_dir:
            registry = ToolRegistry.default(Path(tmp_dir))
        result = registry.execute("nonexistent_tool", {})
        self.assertFalse(result["ok"])
        self.assertIn("Unknown tool", result["error"])

    def test_schema_list_matches_registered_names(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            registry = ToolRegistry.default(Path(tmp_dir))
        schema_names = sorted(s["function"]["name"] for s in registry.schemas())
        self.assertEqual(schema_names, sorted(registry.names()))


class IsolatedRegistrationsHarness:
    """Context manager replacing the module-level _REGISTRATIONS with a fresh one."""

    def __init__(self) -> None:
        import llmc.tools._registry as mod
        self._mod = mod
        self._original = mod._REGISTRATIONS

    def __enter__(self) -> _Registrations:
        fresh = _Registrations()
        self._mod._REGISTRATIONS = fresh
        return fresh

    def __exit__(self, *args: object) -> None:
        self._mod._REGISTRATIONS = self._original


class RegisterToolDecoratorTests(unittest.TestCase):
    """[SP_LLMC_06_06] — decorator contract, name validation, duplicates."""

    def _ctx(self, tmp_dir: str) -> RuntimeContext:
        return RuntimeContext(
            root_dir=Path(tmp_dir),
            config=load_config(),
            env=dict(os.environ),
        )

    def test_registration_populates_registry(self) -> None:
        with IsolatedRegistrationsHarness() as regs, TemporaryDirectory() as tmp_dir:
            @register_tool("fake_a")
            def _factory(_ctx: RuntimeContext) -> BuiltinTool:
                return _FakeTool("fake_a")

            registry = ToolRegistry.build(self._ctx(tmp_dir))
            self.assertIn("fake_a", registry.names())

    def test_invalid_name_rejected_immediately(self) -> None:
        with IsolatedRegistrationsHarness():
            with self.assertRaises(ToolRegistrationError):
                register_tool("Bad-Name!")  # contains hyphen and uppercase — not allowed

    def test_duplicate_name_from_different_modules_raises(self) -> None:
        with IsolatedRegistrationsHarness() as regs:
            # Manually add a registration as if from module "other".
            from llmc.tools._registry import _Registration
            regs.add(_Registration(
                name="dup",
                module="other",
                factory=lambda _ctx: _FakeTool("dup"),
                idempotent=False,
            ))
            with self.assertRaises(DuplicateToolError):
                @register_tool("dup")
                def _factory(_ctx: RuntimeContext) -> BuiltinTool:
                    return _FakeTool("dup")

    def test_same_module_reimport_is_idempotent(self) -> None:
        with IsolatedRegistrationsHarness() as regs, TemporaryDirectory() as tmp_dir:
            @register_tool("reimport_me")
            def _factory(_ctx: RuntimeContext) -> BuiltinTool:
                return _FakeTool("reimport_me")

            @register_tool("reimport_me")  # same module — must not raise
            def _factory_v2(_ctx: RuntimeContext) -> BuiltinTool:
                return _FakeTool("reimport_me")

            registry = ToolRegistry.build(self._ctx(tmp_dir))
            # Exactly one entry for that name despite double-register.
            self.assertEqual(registry.names().count("reimport_me"), 1)

    def test_factory_name_mismatch_raises_tool_registration_error(self) -> None:
        with IsolatedRegistrationsHarness(), TemporaryDirectory() as tmp_dir:
            @register_tool("declared_name")
            def _factory(_ctx: RuntimeContext) -> BuiltinTool:
                return _FakeTool("wrong_name_from_factory")

            with self.assertRaises(ToolRegistrationError):
                ToolRegistry.build(self._ctx(tmp_dir))


if __name__ == "__main__":
    unittest.main()
