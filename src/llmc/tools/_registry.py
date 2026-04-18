from __future__ import annotations

import pkgutil
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Mapping, Protocol

from llmc.config import AppConfig


# [SP_LLMC_06_01] Tool name format.
_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")


class BuiltinTool(Protocol):
    name: str

    def schema(self) -> dict[str, Any]: ...

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]: ...


class DuplicateToolError(Exception):
    """Raised when two distinct modules register the same tool name."""


class ToolRegistrationError(Exception):
    """Raised when a tool factory produces an instance inconsistent with its registration."""


@dataclass(slots=True, frozen=True)
class RuntimeContext:
    # [SP_LLMC_06_06] RuntimeContext carrier passed to tool factories.
    root_dir: Path
    config: AppConfig
    env: Mapping[str, str]


# Factory signature: (RuntimeContext) -> BuiltinTool.
Factory = Callable[[RuntimeContext], BuiltinTool]


@dataclass(slots=True)
class _Registration:
    name: str
    module: str
    factory: Factory
    idempotent: bool


class _Registrations:
    """Encapsulated module-level store for tool registrations.

    Decorator-based registration needs a single import-time target; this class
    contains that state so the module itself remains a frozen reference
    (complying with R_ARCH_06 — state lives inside a class instance).
    """

    def __init__(self) -> None:
        self._entries: list[_Registration] = []
        # (name, module) → registration index, to dedupe re-imports of the same module.
        self._by_name_module: dict[tuple[str, str], int] = {}
        # name → owning module, to detect cross-module duplicates.
        self._name_owners: dict[str, str] = {}

    def add(self, reg: _Registration) -> None:
        key = (reg.name, reg.module)
        if key in self._by_name_module:
            # Same module re-imported (e.g. during test reloads); silently refresh.
            self._entries[self._by_name_module[key]] = reg
            return
        owner = self._name_owners.get(reg.name)
        if owner is not None and owner != reg.module:
            raise DuplicateToolError(
                f"tool {reg.name!r} already registered by {owner!r}; "
                f"conflicting attempt from {reg.module!r}"
            )
        self._name_owners[reg.name] = reg.module
        self._by_name_module[key] = len(self._entries)
        self._entries.append(reg)

    def all(self) -> list[_Registration]:
        return list(self._entries)

    def clear(self) -> None:
        """Test helper: wipe all registrations. Not used in production paths."""
        self._entries.clear()
        self._by_name_module.clear()
        self._name_owners.clear()


_REGISTRATIONS = _Registrations()


def register_tool(
    name: str,
    *,
    idempotent: bool = False,
) -> Callable[[Factory], Factory]:
    """Decorator that registers a tool factory under ``name``.

    Implements [SP_LLMC_06_06]. Validates the name format, records the
    factory together with its originating module for import-time dedupe,
    and returns the factory unchanged so it remains testable on its own.
    """
    if not isinstance(name, str) or not _NAME_RE.match(name):
        raise ToolRegistrationError(
            f"invalid tool name {name!r}; must match [a-z][a-z0-9_]*"
        )

    def decorator(factory: Factory) -> Factory:
        module = getattr(factory, "__module__", "<unknown>")
        _REGISTRATIONS.add(_Registration(
            name=name,
            module=module,
            factory=factory,
            idempotent=idempotent,
        ))
        return factory

    return decorator


class ToolRegistry:
    """Public lookup facade over registered tools. [SP_LLMC_06_01]."""

    def __init__(self, tools: list[BuiltinTool], idempotent_names: set[str] | None = None) -> None:
        self._tools: dict[str, BuiltinTool] = {}
        for tool in tools:
            self._tools[tool.name] = tool
        self._idempotent: set[str] = set(idempotent_names or ())

    @classmethod
    def default(cls, root_dir: Path) -> "ToolRegistry":
        """Build a registry from auto-discovered, registered tools.

        Implements [SP_LLMC_06_01] default construction and delegates to
        [SP_LLMC_06_07] for discovery.
        """
        _discover()
        # Local import to avoid circulars at module load.
        from llmc.config import load_config
        import os

        ctx = RuntimeContext(
            root_dir=root_dir,
            config=load_config(),
            env=dict(os.environ),
        )
        return cls.build(ctx)

    @classmethod
    def build(cls, ctx: RuntimeContext) -> "ToolRegistry":
        """Instantiate all registered factories against ``ctx``.

        Separated from ``default`` so tests can inject a custom context
        without touching real environment or on-disk config.
        """
        tools: list[BuiltinTool] = []
        idempotent: set[str] = set()
        for reg in _REGISTRATIONS.all():
            try:
                instance = reg.factory(ctx)
            except Exception as exc:
                raise ToolRegistrationError(
                    f"factory for tool {reg.name!r} (module {reg.module!r}) raised: {exc}"
                ) from exc
            if getattr(instance, "name", None) != reg.name:
                raise ToolRegistrationError(
                    f"factory for tool {reg.name!r} produced instance with name "
                    f"{getattr(instance, 'name', None)!r}; names must match"
                )
            tools.append(instance)
            if reg.idempotent:
                idempotent.add(reg.name)
        return cls(tools, idempotent_names=idempotent)

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.schema() for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {"ok": False, "error": f"Unknown tool: {name}", "tool": name}
        return tool.execute(arguments)

    def names(self) -> list[str]:
        return list(self._tools.keys())

    def is_idempotent(self, name: str) -> bool:
        return name in self._idempotent


def _discover() -> None:
    """Import every non-private submodule of ``llmc.tools``. [SP_LLMC_06_07].

    Import failures propagate — a broken tool module must fail loudly at startup
    rather than be silently skipped.
    """
    import llmc.tools as _pkg

    for module_info in pkgutil.walk_packages(_pkg.__path__, prefix="llmc.tools."):
        short = module_info.name.rsplit(".", 1)[-1]
        if short.startswith("_"):
            continue
        __import__(module_info.name)
