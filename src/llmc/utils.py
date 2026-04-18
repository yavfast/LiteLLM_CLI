from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, TypeVar

T = TypeVar("T")


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")


def token_count(text: str) -> int:
    if not text:
        return 0
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(text))
    except Exception:
        return max(1, math.ceil(len(text) / 4))


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower())
    return cleaned.strip("-") or "default"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def dedupe_preserve_order(items: Iterable[T]) -> list[T]:
    seen: set[T] = set()
    result: list[T] = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        result.append(item)
    return result


def trim_lines(text: str, max_lines: int) -> str:
    lines = text.splitlines()
    if len(lines) <= max_lines:
        return text
    tail = lines[-min(5, max_lines) :]
    return f"[LOGS: {len(lines)} lines, showing last {len(tail)}]\n" + "\n".join(tail)


# [SP_RET_01_01] Common English stop-words for keyword extraction
STOP_WORDS: frozenset[str] = frozenset({
    "the", "and", "for", "are", "but", "not", "you", "all", "can", "her",
    "was", "one", "our", "out", "has", "have", "had", "that", "this", "with",
    "from", "they", "been", "said", "each", "which", "their", "will", "other",
    "about", "many", "then", "them", "these", "some", "would", "make", "like",
    "into", "time", "very", "when", "come", "could", "more", "also", "back",
    "after", "only", "its", "over", "such", "than", "what", "there", "does",
    "just", "where", "most", "should", "through", "much", "before", "those",
    "same", "how", "because", "any", "between", "too", "own", "being", "were",
    "now", "during", "both", "who", "get", "use", "may", "while",
})


# [SP_RET_02_01]
def extract_keywords(text: str) -> set[str]:
    """Extract significant keywords from text (lowercase, stop-words removed, len >= 3)."""
    tokens = re.findall(r"\w+", text.lower())
    return {t for t in tokens if len(t) >= 3 and t not in STOP_WORDS}


# [SP_RET_02_02]
def keyword_overlap(query_kw: set[str], candidate_kw: set[str]) -> float:
    """Compute normalized overlap between query and candidate keyword sets."""
    if not query_kw:
        return 0.0
    return len(query_kw & candidate_kw) / len(query_kw)