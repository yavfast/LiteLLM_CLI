from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from llmc.shell import ShellTool
from llmc.tools._registry import BuiltinTool, RuntimeContext, register_tool


@dataclass(slots=True)
class ShellExecuteTool:
    cwd: Path
    timeout: int = 30
    output_max_lines: int = 50

    name: str = "shell_execute"

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Execute an arbitrary shell command on the local machine and return its output.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "command": {
                            "type": "string",
                            "description": "The shell command to execute.",
                        },
                    },
                    "required": ["command"],
                },
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        command = str(arguments.get("command", "")).strip()
        if not command:
            return {"ok": False, "error": "Empty command"}
        shell = ShellTool(self.cwd, self.timeout, self.output_max_lines)
        result = shell.run(command)
        return {
            "ok": result.exit_code == 0,
            "exit_code": result.exit_code,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }


@register_tool("shell_execute", idempotent=False)
def _factory(ctx: RuntimeContext) -> BuiltinTool:
    return ShellExecuteTool(
        cwd=ctx.root_dir,
        timeout=ctx.config.tools.shell_timeout,
        output_max_lines=ctx.config.tools.output_max_lines,
    )
