from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

from llmc.models import ShellResult
from llmc.utils import trim_lines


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


def safe_loadavg() -> tuple[float, float, float] | None:
    try:
        loads = os.getloadavg()
    except (AttributeError, OSError):
        return None
    return tuple(round(value, 3) for value in loads)


def read_meminfo() -> dict[str, Any]:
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
