from __future__ import annotations

from pathlib import Path

from llmc.models import RoleDefinition


class RoleRegistry:
    def __init__(self, roles_dir: Path) -> None:
        self.roles_dir = roles_dir

    def load_all(self) -> dict[str, RoleDefinition]:
        roles: dict[str, RoleDefinition] = {}
        for path in sorted(self.roles_dir.glob("*.ai.md")):
            name = path.stem.split(".")[0]
            context_path = self.roles_dir / "_contexts" / f"{name}.context.md"
            roles[name] = RoleDefinition(
                name=name,
                file_path=path,
                content=path.read_text(encoding="utf-8"),
                context_path=context_path if context_path.exists() else None,
            )
        return roles

    def resolve_for_tags(self, tags: list[str]) -> str:
        tag_set = set(tags)
        if {"#review", "#bug"} & tag_set:
            return "code_reviewer"
        if {"#architecture", "#docs"} & tag_set:
            return "researcher"
        if {"#refactor", "#code"} & tag_set:
            return "refactorer"
        return "researcher"