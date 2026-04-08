from __future__ import annotations

import math
from datetime import datetime, timezone
from pathlib import Path

from llmc.config import AppConfig
from llmc.models import ContextAssembly, ContextLayer, Message
from llmc.utils import dedupe_preserve_order, ensure_dir, extract_keywords, keyword_overlap, token_count


class ContextManager:
    def __init__(self, root_dir: Path, config: AppConfig) -> None:
        self.root_dir = root_dir
        self.config = config
        self.contexts_dir = ensure_dir(root_dir / "contexts")
        self.project_dir = ensure_dir(self.contexts_dir / "projects" / "default")
        self.topic_dir = ensure_dir(self.contexts_dir / "topics")
        self.roles_dir = ensure_dir(root_dir / "roles")

    # [SP_RET_02_03] Augmented scoring with keyword overlap and content scores
    def score_message(self, message: Message, current_tags: list[str], now_ts: datetime | None = None, query_keywords: set[str] | None = None) -> float:
        now_ts = now_ts or datetime.now(timezone.utc)
        try:
            message_ts = datetime.fromisoformat(message.ts)
            # Normalize: ensure both are aware for subtraction
            if message_ts.tzinfo is None:
                message_ts = message_ts.replace(tzinfo=timezone.utc)
        except ValueError:
            message_ts = now_ts
        age_hours = max(0.0, (now_ts - message_ts).total_seconds() / 3600)
        freshness = math.exp(-age_hours / 72.0)
        tag_scores: list[float] = []
        for tag in current_tags:
            if tag in message.meta.tag_scores:
                tag_scores.append(message.meta.tag_scores[tag])
            elif tag in message.meta.tags:
                tag_scores.append(0.7)
        tag_relevance = sum(tag_scores) / len(tag_scores) if tag_scores else 0.0
        # ContentScores.importance is already 0.0–1.0
        importance = max(0.0, min(1.0, message.meta.importance))
        context_boost = 0.1 if message.meta.context == "project:default" else 0.0
        kw_score = 0.0
        if query_keywords:
            msg_text = message.meta.summary if message.summary_only else message.content
            candidate_kw = extract_keywords(msg_text)
            kw_score = keyword_overlap(query_keywords, candidate_kw)
        score = 0.15 * freshness + 0.40 * tag_relevance + 0.15 * kw_score + 0.30 * importance + context_boost
        return max(0.0, min(1.0, score))

    # [SP_RET_02_05]
    def assemble_context(self, messages: list[Message], current_tags: list[str], model: str, user_text: str = "") -> ContextAssembly:
        current_tags = dedupe_preserve_order(current_tags)
        budget = self.config.general.token_budget
        layers: list[ContextLayer] = []

        system_core = self._truncate_to_budget(
            self._build_system_core(model),
            int(budget * self.config.context.system_core_pct / 100),
        )
        layers.append(
            ContextLayer(
                name="system_core",
                budget_pct=self.config.context.system_core_pct,
                content=system_core,
                token_count=token_count(system_core),
            )
        )

        project_state = self._truncate_to_budget(
            self._load_project_state(current_tags),
            int(budget * self.config.context.project_state_pct / 100),
        )
        layers.append(
            ContextLayer(
                name="project_state",
                budget_pct=self.config.context.project_state_pct,
                content=project_state,
                token_count=token_count(project_state),
            )
        )

        topic_context = self._truncate_to_budget(
            self._build_topic_context(messages, current_tags, user_text),
            int(budget * self.config.context.topic_context_pct / 100),
        )
        layers.append(
            ContextLayer(
                name="topic_context",
                budget_pct=self.config.context.topic_context_pct,
                content=topic_context,
                token_count=token_count(topic_context),
            )
        )

        active_window = self._truncate_to_budget(
            self._build_active_window(messages),
            int(budget * self.config.context.active_window_pct / 100),
        )
        layers.append(
            ContextLayer(
                name="active_window",
                budget_pct=self.config.context.active_window_pct,
                content=active_window,
                token_count=token_count(active_window),
            )
        )

        return ContextAssembly(token_budget=budget, layers=layers, active_tags=current_tags)

    # Tags excluded from topic file creation (too generic)
    _SKIP_TOPIC_TAGS: frozenset[str] = frozenset({
        "#general", "#assistant", "#mock", "#tools",
    })

    def update_contexts(self, message: Message, current_tags: list[str] | None = None) -> None:
        if not message.meta.summary:
            return
        # Project state: only high-significance facts
        if message.meta.scores.significance >= 0.6:
            self._append_fact(self.project_dir / "_state.md", "Project State", message)
        # Topic files: only for relevant tags with sufficient score
        for tag in message.meta.tags:
            if not tag.startswith("#") or ":" in tag:
                continue
            if tag in self._SKIP_TOPIC_TAGS:
                continue
            tag_score = message.meta.tag_scores.get(tag, 0.0)
            if tag_score < 0.5:
                continue
            # If current_tags provided, skip tags not in current conversation
            if current_tags and tag not in current_tags:
                continue
            topic_name = tag[1:].replace("/", "-")
            self._append_fact(self.topic_dir / f"{topic_name}.md", f"Topic {tag}", message)

    def _append_fact(self, path: Path, title: str, message: Message) -> None:
        if path.exists():
            content = path.read_text(encoding="utf-8")
        else:
            content = f"# {title}\n\n"
        short_ts = self._short_ts(message.ts)
        entry = f"- [{short_ts}] {message.meta.summary}\n"
        if message.meta.summary not in content:
            content += entry
            path.write_text(content, encoding="utf-8")

    @staticmethod
    def _short_ts(ts: str) -> str:
        """Extract YYYY-MM-DD HH:MM from any timestamp format."""
        try:
            dt = datetime.fromisoformat(ts)
            return dt.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            return ts[:16]

    def _build_system_core(self, model: str) -> str:
        role_file = self.roles_dir / "main_agent.ai.md"
        role_text = role_file.read_text(encoding="utf-8") if role_file.exists() else "Main agent role is missing."
        return (
            f"MODEL: {model}\n"
            "Return JSON with keys user_meta, assistant_meta, response.\n"
            "Preserve concise, factual responses.\n\n"
            f"ROLE_DEFINITION:\n{role_text}"
        )

    def _load_project_state(self, current_tags: list[str]) -> str:
        files = [self.project_dir / "_state.md", self.project_dir / "architecture.md"]
        skill_dir = self.project_dir / "skills"
        if skill_dir.exists():
            files.extend(sorted(skill_dir.glob("*.md")))
        chunks: list[str] = []
        for file_path in files:
            if not file_path.exists():
                continue
            text = file_path.read_text(encoding="utf-8").strip()
            if current_tags and any(tag[1:] in text.lower() for tag in current_tags if tag.startswith("#")):
                chunks.append(text)
            elif file_path.name in {"_state.md", "architecture.md"}:
                chunks.append(text)
        return "\n\n".join(chunks) or "No project state yet."

    # [SP_RET_02_04]
    def _build_topic_context(self, messages: list[Message], current_tags: list[str], user_text: str = "") -> str:
        query_kw = extract_keywords(user_text) if user_text else set()
        scored = []
        for message in messages[:-4] if len(messages) > 4 else []:
            scored.append((self.score_message(message, current_tags, query_keywords=query_kw), message))
        scored.sort(key=lambda item: item[0], reverse=True)
        selected = [message for _, message in scored[:8]]
        blocks = [self._render_message_block(message) for message in selected if message.meta.importance >= 0.1]
        return "\n\n".join(blocks) or "No topic context available."

    def _build_active_window(self, messages: list[Message]) -> str:
        window = messages[-4:]
        if not window:
            return "No recent conversation."
        return "\n\n".join(self._render_message_block(message) for message in window)

    def _render_message_block(self, message: Message) -> str:
        summary_prefix = "[summary] " if message.summary_only else ""
        return (
            f"{message.role.upper()} @ {message.ts}\n"
            f"tags: {' '.join(message.meta.tags)}\n"
            f"summary: {message.meta.summary}\n"
            f"content: {summary_prefix}{message.content}"
        )

    def _truncate_to_budget(self, text: str, max_tokens: int) -> str:
        if token_count(text) <= max_tokens:
            return text
        approx_chars = max_tokens * 4
        return text[:approx_chars].rstrip() + "\n[TRUNCATED]"