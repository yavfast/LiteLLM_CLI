from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from llmc.models import SubagentResult, SubagentTask
from llmc.roles import RoleRegistry


def spawn_subagent(root_dir: Path, task_description: str, tags: list[str], provider: str = "auto") -> str:
    role_name = RoleRegistry(root_dir / "roles").resolve_for_tags(tags)
    command = [
        sys.executable,
        "-m",
        "llmc",
        "run",
        task_description,
        "--role",
        role_name,
        "--json",
    ]
    if provider != "auto":
        command.extend(["--model", provider])
    completed = subprocess.run(
        command,
        cwd=root_dir,
        text=True,
        capture_output=True,
        check=False,
    )
    if completed.returncode != 0:
        return f"Subagent failed with exit code {completed.returncode}: {completed.stderr.strip()}"
    try:
        payload = json.loads(completed.stdout)
        return str(payload.get("response", completed.stdout)).strip()
    except json.JSONDecodeError:
        return completed.stdout.strip()


def _run_single_task(root_dir: Path, task: SubagentTask) -> SubagentResult:
    """Execute a single subagent task and wrap the result."""
    role_registry = RoleRegistry(root_dir / "roles")
    role_name = role_registry.resolve_for_tags(task.tags)
    response = spawn_subagent(root_dir, task.description, task.tags, task.provider)
    success = not response.startswith("Subagent failed")
    return SubagentResult(task=task, role=role_name, response=response, success=success)


def spawn_subagents(root_dir: Path, tasks: list[SubagentTask], max_workers: int = 4) -> list[SubagentResult]:
    """[SP_MSA_02_01] Run multiple subagent tasks concurrently."""
    if not tasks:
        return []
    results: list[SubagentResult] = []
    effective_workers = min(max_workers, len(tasks))
    with ThreadPoolExecutor(max_workers=effective_workers) as executor:
        futures = {executor.submit(_run_single_task, root_dir, task): task for task in tasks}
        for future in as_completed(futures):
            results.append(future.result())
    return results


def format_multi_results(results: list[SubagentResult]) -> str:
    """[SP_MSA_02_02] Format multiple subagent results into a readable string."""
    if not results:
        return "No subagent results."
    parts: list[str] = []
    for i, r in enumerate(results, 1):
        status = "OK" if r.success else "FAILED"
        parts.append(f"### Subagent {i} [{status}] (role: {r.role})\n**Task:** {r.task.description}\n{r.response}")
    return "\n\n".join(parts)