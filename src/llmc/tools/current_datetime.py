from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from llmc.tools._registry import BuiltinTool, RuntimeContext, register_tool


@dataclass(slots=True)
class CurrentDateTimeTool:
    name: str = "current_datetime"

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Get the current date and time in UTC and local timezone.",
                "parameters": {
                    "type": "object",
                    "properties": {},
                },
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        now_local = datetime.now().astimezone()
        return {
            "ok": True,
            "utc": now_utc.isoformat(),
            "local": now_local.isoformat(),
            "timezone": str(now_local.tzinfo),
            "date": now_local.strftime("%Y-%m-%d"),
            "time": now_local.strftime("%H:%M:%S"),
            "weekday": now_local.strftime("%A"),
        }


@register_tool("current_datetime", idempotent=True)
def _factory(_ctx: RuntimeContext) -> BuiltinTool:
    return CurrentDateTimeTool()
