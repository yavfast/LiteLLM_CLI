import unittest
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


if __name__ == "__main__":
    unittest.main()