from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol
from urllib.request import Request, urlopen

from llmc.models import ShellResult
from llmc.utils import trim_lines

from datetime import datetime, timezone


class ShellTool:
    def __init__(self, cwd: Path, timeout: int, output_max_lines: int) -> None:
        self.cwd = cwd
        self.timeout = timeout
        self.output_max_lines = output_max_lines

    def run(self, command: str) -> ShellResult:
        completed = subprocess.run(
            command,
            shell=True,
            cwd=self.cwd,
            text=True,
            capture_output=True,
            timeout=self.timeout,
            check=False,
        )
        return ShellResult(
            stdout=trim_lines(completed.stdout, self.output_max_lines),
            stderr=trim_lines(completed.stderr, self.output_max_lines),
            exit_code=completed.returncode,
        )


class BuiltinTool(Protocol):
    name: str

    def schema(self) -> dict[str, Any]: ...

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]: ...


@dataclass(slots=True)
class TavilyWebSearchTool:
    api_key: str | None
    timeout: int = 20

    name: str = "web_search_tavily"

    def schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": "Search the web using Tavily for current information, news, weather, finance, and general facts.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "The search query in natural language."},
                        "topic": {
                            "type": "string",
                            "enum": ["general", "news"],
                            "description": "Use 'news' for recent events and headlines; otherwise use 'general'.",
                        },
                        "max_results": {
                            "type": "integer",
                            "description": "Maximum number of results to return.",
                            "default": 5,
                        },
                    },
                    "required": ["query"],
                },
            },
        }

    def execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key:
            return {
                "ok": False,
                "error": "TAVILY_API_KEY is not configured",
                "query": str(arguments.get("query", "")),
            }
        query = str(arguments.get("query", "")).strip()
        topic = str(arguments.get("topic", "general")).strip() or "general"
        max_results = int(arguments.get("max_results", 5) or 5)
        payload = {
            "api_key": self.api_key,
            "query": query,
            "topic": topic,
            "max_results": max(1, min(10, max_results)),
            "search_depth": "advanced",
            "include_answer": True,
            "include_raw_content": False,
        }
        request = Request(
            "https://api.tavily.com/search",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                result = json.loads(response.read().decode("utf-8"))
        except Exception as exc:
            return {"ok": False, "error": str(exc), "query": query, "topic": topic}
        normalized_results = []
        for item in result.get("results", [])[:max_results]:
            normalized_results.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "content": item.get("content", ""),
                    "score": item.get("score", 0),
                }
            )
        return {
            "ok": True,
            "query": query,
            "topic": topic,
            "answer": result.get("answer", ""),
            "results": normalized_results,
        }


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
        memory = _read_meminfo()
        load_avg = _safe_loadavg()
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


class ToolRegistry:
    def __init__(self, tools: list[BuiltinTool]) -> None:
        self._tools = {tool.name: tool for tool in tools}

    @classmethod
    def default(cls, root_dir: Path) -> "ToolRegistry":
        return cls(
            [
                TavilyWebSearchTool(api_key=os.environ.get("TAVILY_API_KEY")),
                SystemStatusTool(root_dir=root_dir),
                ShellExecuteTool(cwd=root_dir),
                CurrentDateTimeTool(),
            ]
        )

    def schemas(self) -> list[dict[str, Any]]:
        return [tool.schema() for tool in self._tools.values()]

    def execute(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {"ok": False, "error": f"Unknown tool: {name}", "tool": name}
        return tool.execute(arguments)

    def names(self) -> list[str]:
        return list(self._tools.keys())


def _safe_loadavg() -> tuple[float, float, float] | None:
    try:
        loads = os.getloadavg()
    except (AttributeError, OSError):
        return None
    return tuple(round(value, 3) for value in loads)


def _read_meminfo() -> dict[str, Any]:
    meminfo_path = Path("/proc/meminfo")
    if not meminfo_path.exists():
        return {"available": False}
    data: dict[str, int] = {}
    for line in meminfo_path.read_text(encoding="utf-8").splitlines():
        if ":" not in line:
            continue
        key, raw_value = line.split(":", 1)
        parts = raw_value.strip().split()
        if not parts:
            continue
        value_kb = int(parts[0])
        data[key] = value_kb * 1024
    total = data.get("MemTotal", 0)
    available = data.get("MemAvailable", 0)
    used = max(0, total - available)
    return {
        "available": True,
        "total_bytes": total,
        "available_bytes": available,
        "used_bytes": used,
        "used_pct": round((used / total) * 100, 2) if total else 0.0,
    }