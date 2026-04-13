from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from llmc.models import Message, SessionHandle
from llmc.utils import ensure_dir


class SessionStore:
    def __init__(self, sessions_dir: Path) -> None:
        self.sessions_dir = ensure_dir(sessions_dir)

    def create_session(self, session_id: str) -> SessionHandle:
        handle = SessionHandle(session_id=session_id, file_path=self.sessions_dir / f"{session_id}.jsonl")
        handle.file_path.touch(exist_ok=True)
        return handle

    def get_or_create_active_session(self, session_id: str) -> SessionHandle:
        path = self.sessions_dir / f"{session_id}.jsonl"
        if path.exists():
            return SessionHandle(session_id=session_id, file_path=path)
        # Only resume today's sessions (UTC). A stale file from a previous day
        # starts a new session instead of silently extending yesterday's log.
        today_prefix = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        existing = sorted(self.sessions_dir.glob(f"{today_prefix}-*.jsonl"))
        if existing:
            latest = existing[-1]
            return SessionHandle(session_id=latest.stem, file_path=latest)
        return self.create_session(session_id)

    def append(self, handle: SessionHandle, message: Message) -> None:
        with handle.file_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(message.to_record(), ensure_ascii=False) + "\n")

    def load_messages(self, handle: SessionHandle) -> list[Message]:
        if not handle.file_path.exists():
            return []
        messages: list[Message] = []
        with handle.file_path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                messages.append(Message.from_record(json.loads(line)))
        return messages

    def rewrite(self, handle: SessionHandle, messages: list[Message]) -> None:
        with handle.file_path.open("w", encoding="utf-8") as fh:
            for message in messages:
                fh.write(json.dumps(message.to_record(), ensure_ascii=False) + "\n")

    def compact(self, handle: SessionHandle, keep_last_n: int = 4) -> list[Message]:
        messages = self.load_messages(handle)
        if len(messages) <= keep_last_n:
            return messages
        keep = messages[-keep_last_n:]
        preserved = [message for message in messages[:-keep_last_n] if message.pinned]
        compacted: list[Message] = preserved
        for message in messages[:-keep_last_n]:
            if message.pinned:
                continue
            summary = message.meta.summary or message.content.strip().splitlines()[0][:160]
            compacted.append(
                Message(
                    role=message.role,
                    content=summary,
                    meta=message.meta,
                    ts=message.ts,
                    pinned=False,
                    summary_only=True,
                )
            )
        result = compacted + keep
        self.rewrite(handle, result)
        return result