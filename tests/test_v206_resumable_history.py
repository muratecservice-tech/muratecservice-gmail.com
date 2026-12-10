import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cloud_history import (
    checkpoint_paths, load_or_create_checkpoint, read_checkpoint_rows,
    write_checkpoint_rows, clear_batch_checkpoints,
)


class ResumableCheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.patch = patch("cloud_history.HISTORY", self.root)
        self.patch.start()
        self.stocks = [{"stock_id": f"{2330+i:04d}", "stock_name": f"Stock {i}"}
                       for i in range(120)]

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def test_checkpoint_records_completed_chunks_and_rows(self):
        meta, _ = checkpoint_paths(0)
        state = load_or_create_checkpoint(0, self.stocks, "2026-12-09",
                                          "2023-11-29", 50)
        rows = {
            ("2330", "2026-12-09"): {
                "stock_id": "2330", "date": "2026-12-09", "close": 100
            }
        }
        chunk = meta.parent / "batch-000-chunk-000.jsonl.gz"
        write_checkpoint_rows(chunk, rows)
        state["completed_chunks"] = [0]
        from cloud_history import atomic_json
        atomic_json(meta, state)

        restored = load_or_create_checkpoint(0, self.stocks, "2026-12-09",
                                             "2023-11-29", 50)
        self.assertEqual(restored["completed_chunks"], [0])
        self.assertEqual(read_checkpoint_rows(chunk), rows)

    def test_checkpoint_keeps_original_target_when_daily_snapshot_advances(self):
        first = load_or_create_checkpoint(1, self.stocks, "2026-12-09",
                                          "2023-11-29", 50)
        second = load_or_create_checkpoint(1, self.stocks, "2026-12-10",
                                           "2023-11-29", 50)
        self.assertEqual(first["target_end_date"], "2026-12-09")
        self.assertEqual(second["target_end_date"], "2026-12-09")

    def test_changed_universe_resets_checkpoint(self):
        meta, _ = checkpoint_paths(2)
        state = load_or_create_checkpoint(2, self.stocks, "2026-12-09",
                                          "2023-11-29", 50)
        state["completed_chunks"] = [0]
        from cloud_history import atomic_json
        atomic_json(meta, state)
        changed = self.stocks[:-1] + [{"stock_id": "9999", "stock_name": "New"}]
        restored = load_or_create_checkpoint(2, changed, "2026-12-09",
                                             "2023-11-29", 50)
        self.assertEqual(restored["completed_chunks"], [])
        self.assertNotEqual(restored["universe_sha256"], state["universe_sha256"])

    def test_clear_checkpoint_removes_metadata_and_chunks(self):
        meta, _ = checkpoint_paths(3)
        load_or_create_checkpoint(3, self.stocks, "2026-12-09",
                                  "2023-11-29", 50)
        chunk = meta.parent / "batch-003-chunk-000.jsonl.gz"
        write_checkpoint_rows(chunk, {})
        clear_batch_checkpoints(3)
        self.assertFalse(meta.exists())
        self.assertFalse(chunk.exists())


if __name__ == "__main__":
    unittest.main()
