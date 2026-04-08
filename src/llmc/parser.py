from __future__ import annotations

import re
import shlex
from pathlib import Path

from llmc.models import ParsedInput
from llmc.utils import dedupe_preserve_order

FILE_REF_PATTERN = re.compile(r"(?<!\S)@([^\s]+)")
HASHTAG_PATTERN = re.compile(r"#[a-zA-Z0-9_\-/]+")

EXTENSION_TAGS = {
    ".py": ["#code", "#python"],
    ".md": ["#docs"],
    ".json": ["#data"],
    ".yaml": ["#config"],
    ".yml": ["#config"],
    ".js": ["#code", "#javascript"],
    ".ts": ["#code", "#typescript"],
    ".css": ["#css", "#ui"],
    ".html": ["#html", "#ui"],
}

KEYWORD_TAGS = {
    "bug": "#bug",
    "error": "#bug",
    "refactor": "#refactor",
    "review": "#review",
    "test": "#testing",
    "context": "#context",
    "role": "#roles",
    "shell": "#shell",
    "model": "#llm",
    "architecture": "#architecture",
}


def parse_user_input(raw: str) -> ParsedInput:
    stripped = raw.strip()
    if stripped.startswith("/"):
        tokens = shlex.split(stripped)
        command = tokens[0][1:] if tokens else ""
        return ParsedInput(
            raw=raw,
            text="",
            file_refs=[],
            is_slash_command=True,
            command_name=command,
            command_args=tokens[1:],
        )
    file_refs = FILE_REF_PATTERN.findall(raw)
    text = FILE_REF_PATTERN.sub("", raw).strip()
    return ParsedInput(raw=raw, text=text, file_refs=file_refs)


def infer_tags(text: str, file_refs: list[str] | None = None) -> list[str]:
    tags = HASHTAG_PATTERN.findall(text)
    lower_text = text.lower()
    for keyword, tag in KEYWORD_TAGS.items():
        if keyword in lower_text:
            tags.append(tag)
    for ref in file_refs or []:
        path = Path(ref)
        tags.extend(EXTENSION_TAGS.get(path.suffix.lower(), []))
        if path.is_dir() or ref.endswith("/"):
            tags.append("#directory")
        if path.name:
            tags.append(f"#file:{path.name.lower()}")
    if not tags:
        tags.append("#general")
    return dedupe_preserve_order(tags)