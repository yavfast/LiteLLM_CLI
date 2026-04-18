"""llmc.tools — package of built-in tools.

Adding a tool:
    1. Drop a new module ``src/llmc/tools/<name>.py``.
    2. Decorate a factory with ``@register_tool(name=...)`` — see
       [SP_LLMC_06_06] in ``docs/llmc_runtime.sp.md``.
    3. That is all. Auto-discovery picks it up; no other file needs to change.

Implementation notes and constraints live in [C_LLMC_02_07] /
[SP_LLMC_06_01..07] — consult those before restructuring this package.
"""

from __future__ import annotations

from llmc.shell import ShellTool
from llmc.tools._registry import (
    BuiltinTool,
    DuplicateToolError,
    RuntimeContext,
    ToolRegistrationError,
    ToolRegistry,
    register_tool,
)
from llmc.tools.current_datetime import CurrentDateTimeTool
from llmc.tools.shell_execute import ShellExecuteTool
from llmc.tools.system_status import SystemStatusTool
from llmc.tools.web_search_tavily import TavilyWebSearchTool

__all__ = [
    "BuiltinTool",
    "CurrentDateTimeTool",
    "DuplicateToolError",
    "RuntimeContext",
    "ShellExecuteTool",
    "ShellTool",
    "SystemStatusTool",
    "TavilyWebSearchTool",
    "ToolRegistrationError",
    "ToolRegistry",
    "register_tool",
]
