import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from llmc.models import ContentScores, Message, MessageMeta
from llmc.storage import SessionStore


class StorageTests(unittest.TestCase):
    def test_session_store_append_and_load(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            store = SessionStore(Path(tmp_dir))
            handle = store.create_session("test-session")
            message = Message(role="user", content="hello", meta=MessageMeta(summary="hello", scores=ContentScores(significance=0.1)))
            store.append(handle, message)
            loaded = store.load_messages(handle)
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].content, "hello")

    def test_compact_preserves_recent_messages(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            store = SessionStore(Path(tmp_dir))
            handle = store.create_session("compact-session")
            for index in range(6):
                store.append(
                    handle,
                    Message(
                        role="user",
                        content=f"message {index}",
                        meta=MessageMeta(summary=f"summary {index}", scores=ContentScores(significance=0.2)),
                    ),
                )
            compacted = store.compact(handle, keep_last_n=2)
            self.assertEqual(len(compacted), 6)
            self.assertEqual(compacted[-1].content, "message 5")
            self.assertTrue(compacted[0].summary_only)


    def test_get_or_create_resumes_today_session(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            store = SessionStore(Path(tmp_dir))
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            existing_id = f"{today}-10-00"
            store.create_session(existing_id)
            handle = store.get_or_create_active_session(f"{today}-12-34")
            self.assertEqual(handle.session_id, existing_id)

    def test_get_or_create_skips_stale_date_session(self) -> None:
        with TemporaryDirectory() as tmp_dir:
            store = SessionStore(Path(tmp_dir))
            # File with a clearly past UTC date prefix must NOT be resumed
            (Path(tmp_dir) / "2020-01-01-10-00.jsonl").touch()
            today_id = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H-%M")
            handle = store.get_or_create_active_session(today_id)
            self.assertEqual(handle.session_id, today_id)
            self.assertTrue(handle.file_path.exists())


if __name__ == "__main__":
    unittest.main()