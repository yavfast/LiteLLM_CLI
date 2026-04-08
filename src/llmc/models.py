from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from llmc.utils import now_utc, token_count


def _coerce_score(value: Any, default: float = 0.0) -> float:
    if isinstance(value, (int, float)):
        return max(0.0, min(1.0, float(value)))
    if isinstance(value, str):
        normalized = value.strip().lower()
        named_scores = {
            "none": 0.0,
            "low": 0.2,
            "medium": 0.5,
            "med": 0.5,
            "normal": 0.5,
            "high": 0.8,
            "critical": 1.0,
        }
        if normalized in named_scores:
            return named_scores[normalized]
        try:
            return max(0.0, min(1.0, float(normalized)))
        except ValueError:
            return default
    return default


CONTENT_SCORE_FIELDS: tuple[str, ...] = (
    # Quality
    "credibility", "completeness", "timeliness", "accuracy",
    # Presentation
    "objectivity", "conciseness", "clarity", "structure",
    # Impact
    "significance", "urgency", "originality", "contextuality",
    # Ethics
    "bias_free", "anti_clickbait", "practical_utility",
    # Verification
    "authority", "verifiability",
)


@dataclass(slots=True)
class ContentScores:
    # Mandatory: universal relevance/value indicator (always set)
    value: float = 0.0
    # Optional detailed scores — only filled when relevant to the message
    # 1. Information Quality
    credibility: float = 0.0
    completeness: float = 0.0
    timeliness: float = 0.0
    accuracy: float = 0.0
    # 2. Presentation Form
    objectivity: float = 0.0
    conciseness: float = 0.0
    clarity: float = 0.0
    structure: float = 0.0
    # 3. Context & Impact
    significance: float = 0.0
    urgency: float = 0.0
    originality: float = 0.0
    contextuality: float = 0.0
    # 4. Psychological / Ethics
    bias_free: float = 0.0
    anti_clickbait: float = 0.0
    practical_utility: float = 0.0
    # 5. Technical Verification
    authority: float = 0.0
    verifiability: float = 0.0

    @property
    def importance(self) -> float:
        """Composite importance score (0.0–1.0) for context scoring.

        Uses detailed scores when available, falls back to `value`.
        """
        detailed = (
            0.25 * self.significance
            + 0.20 * self.practical_utility
            + 0.15 * self.completeness
            + 0.15 * self.urgency
            + 0.10 * self.originality
            + 0.10 * self.accuracy
            + 0.05 * self.credibility
        )
        if detailed > 0.01:
            return detailed
        return self.value

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ContentScores":
        if not data or not isinstance(data, dict):
            return cls()
        kwargs: dict[str, float] = {}
        if "value" in data:
            kwargs["value"] = _coerce_score(data["value"], 0.0)
        for field_name in CONTENT_SCORE_FIELDS:
            if field_name in data:
                kwargs[field_name] = _coerce_score(data[field_name], 0.0)
        return cls(**kwargs)

    def to_dict(self) -> dict[str, float]:
        """Sparse serialization: always emit `value`, other fields only when non-zero."""
        result: dict[str, float] = {"value": self.value}
        for field_name in CONTENT_SCORE_FIELDS:
            val = getattr(self, field_name)
            if val > 0.0:
                result[field_name] = val
        return result


@dataclass(slots=True)
class MessageMeta:
    tags: list[str] = field(default_factory=list)
    summary: str = ""
    scores: ContentScores = field(default_factory=ContentScores)
    context: str = ""
    tag_scores: dict[str, float] = field(default_factory=dict)

    @property
    def importance(self) -> float:
        """Composite importance from content scores (0.0–1.0)."""
        return self.scores.importance

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "MessageMeta":
        data = data or {}
        raw_tags = data.get("tags", [])
        tags = [str(tag) for tag in raw_tags] if isinstance(raw_tags, list) else []
        raw_tag_scores = data.get("tag_scores", {})
        tag_scores = (
            {str(tag): _coerce_score(score, 0.0) for tag, score in raw_tag_scores.items()}
            if isinstance(raw_tag_scores, dict)
            else {}
        )
        # Backward compat: old format had "importance" float, new has "scores" dict
        scores: ContentScores
        if "scores" in data and isinstance(data["scores"], dict):
            scores = ContentScores.from_dict(data["scores"])
        elif "importance" in data:
            legacy_imp = _coerce_score(data["importance"], 0.0)
            scores = ContentScores(
                value=legacy_imp,
                significance=legacy_imp,
                practical_utility=legacy_imp,
                completeness=legacy_imp,
                urgency=legacy_imp,
                originality=legacy_imp,
                accuracy=legacy_imp,
                credibility=legacy_imp,
            )
        else:
            scores = ContentScores()
        return cls(
            tags=tags,
            summary=str(data.get("summary", "")),
            scores=scores,
            context=str(data.get("context", "")),
            tag_scores=tag_scores,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "tags": self.tags,
            "summary": self.summary,
            "scores": self.scores.to_dict(),
            "context": self.context,
            "tag_scores": self.tag_scores,
        }


@dataclass(slots=True)
class Message:
    role: str
    content: str
    meta: MessageMeta = field(default_factory=MessageMeta)
    ts: str = field(default_factory=now_utc)
    pinned: bool = False
    token_count: int = 0
    summary_only: bool = False

    def __post_init__(self) -> None:
        if not self.token_count:
            self.token_count = token_count(self.content)

    def to_record(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "content": self.content,
            "meta": self.meta.to_dict(),
            "ts": self.ts,
            "pinned": self.pinned,
            "token_count": self.token_count,
            "summary_only": self.summary_only,
        }

    @classmethod
    def from_record(cls, data: dict[str, Any]) -> "Message":
        return cls(
            role=str(data["role"]),
            content=str(data["content"]),
            meta=MessageMeta.from_dict(data.get("meta")),
            ts=str(data.get("ts", now_utc())),
            pinned=bool(data.get("pinned", False)),
            token_count=int(data.get("token_count", 0) or 0),
            summary_only=bool(data.get("summary_only", False)),
        )


@dataclass(slots=True)
class ContextLayer:
    name: str
    budget_pct: int
    content: str
    token_count: int


@dataclass(slots=True)
class ContextAssembly:
    token_budget: int
    layers: list[ContextLayer]
    active_tags: list[str] = field(default_factory=list)

    @property
    def total_tokens(self) -> int:
        return sum(layer.token_count for layer in self.layers)

    def to_prompt(self) -> str:
        parts = [f"ACTIVE_TAGS: {', '.join(self.active_tags) or '(none)'}"]
        for layer in self.layers:
            parts.append(f"## {layer.name}\n{layer.content}")
        return "\n\n".join(parts)


@dataclass(slots=True)
class SessionHandle:
    session_id: str
    file_path: Path


@dataclass(slots=True)
class ParsedInput:
    raw: str
    text: str
    file_refs: list[str] = field(default_factory=list)
    is_slash_command: bool = False
    command_name: str = ""
    command_args: list[str] = field(default_factory=list)


@dataclass(slots=True)
class StructuredLLMResponse:
    response: str
    user_meta: MessageMeta
    assistant_meta: MessageMeta
    raw_response: str = ""


@dataclass(slots=True)
class CommandOutcome:
    should_exit: bool = False
    message: str = ""
    render_as_markdown: bool = False
    show_context: ContextAssembly | None = None


@dataclass(slots=True)
class ProviderResult:
    content: str
    model: str
    tool_traces: list[dict[str, Any]] = field(default_factory=list)
    thinking: str = "none"


@dataclass(slots=True)
class RoleDefinition:
    name: str
    file_path: Path
    content: str
    context_path: Path | None = None


@dataclass(slots=True)
class ShellResult:
    stdout: str
    stderr: str
    exit_code: int


@dataclass(slots=True)
class SubagentTask:
    description: str
    tags: list[str] = field(default_factory=list)
    provider: str = "auto"


@dataclass(slots=True)
class SubagentResult:
    task: SubagentTask
    role: str
    response: str
    success: bool