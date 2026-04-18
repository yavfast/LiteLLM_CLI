from __future__ import annotations

import os
import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from llmc.shell import read_meminfo, safe_loadavg
from llmc.tools._registry import BuiltinTool, RuntimeContext, register_tool


@dataclass(slots=True)
class SystemStatusTool:
    root_dir: Path

    name: str = "system_status"

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Inspect local machine health including CPU, RAM, storage, OS, and load averages.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "scope": {
                            "type": "string",
                            "enum": ["summary", "cpu", "memory", "storage", "full"],
                            "default": "summary",
                            "description": "Which slice of system status to return.",
                        }
                    },
                },
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        scope = str(arguments.get("scope", "summary") or "summary")
        disk_total, disk_used, disk_free = shutil.disk_usage(self.root_dir)
        memory = read_meminfo()
        load_avg = safe_loadavg()
        cpu_count = os.cpu_count() or 1
        payload = {
            "ok": True,
            "scope": scope,
            "host": platform.node(),
            "platform": platform.platform(),
            "cpu": {
                "count": cpu_count,
                "load_avg": load_avg,
                "load_per_cpu": round(load_avg[0] / cpu_count, 3) if load_avg else None,
            },
            "memory": memory,
            "storage": {
                "path": str(self.root_dir),
                "total_bytes": disk_total,
                "used_bytes": disk_used,
                "free_bytes": disk_free,
                "used_pct": round((disk_used / disk_total) * 100, 2) if disk_total else 0.0,
            },
        }
        if scope == "cpu":
            return {"ok": True, "cpu": payload["cpu"]}
        if scope == "memory":
            return {"ok": True, "memory": payload["memory"]}
        if scope == "storage":
            return {"ok": True, "storage": payload["storage"]}
        return payload


@register_tool("system_status", idempotent=True)
def _factory(ctx: RuntimeContext) -> BuiltinTool:
    return SystemStatusTool(root_dir=ctx.root_dir)
