import gzip
import json
import tempfile
import unittest
from pathlib import Path
from cloud_history import expected_batch_count, batch_is_valid, calculate_manifest_state, write_rows_atomic

class ManifestIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def make_part(self, batch, end="2026-12-09", stocks=350):
        rows = {}
        for i in range(stocks):
            sid = f"{batch*350+i:04d}"
            rows[(sid, end)] = {"stock_id": sid, "date": end, "close": 10}
        file = self.path / f"part-{batch:03d}.jsonl.gz"
        write_rows_atomic(file, rows)
        return {"batch": batch, "file": file.name, "stocks": stocks,
                "rows": len(rows), "data_end_date": end}

    def test_expected_batch_count(self):
        self.assertEqual(expected_batch_count(1098), 4)
        self.assertEqual(expected_batch_count(700), 2)
        self.assertEqual(expected_batch_count(0), 0)

    def test_missing_shard_blocks_complete(self):
        parts = [self.make_part(0), self.make_part(1)]
        state = calculate_manifest_state({"parts": parts}, self.path, 1098, "2026-12-09")
        self.assertFalse(state["all_batches_complete"])
        self.assertEqual(state["completed_batches"], 2)
        self.assertEqual(state["end_date"], "1900-01-01")

    def test_all_four_shards_complete(self):
        parts = [self.make_part(i, stocks=(350 if i < 3 else 48)) for i in range(4)]
        state = calculate_manifest_state({"parts": parts}, self.path, 1098, "2026-12-09")
        self.assertTrue(state["all_batches_complete"])
        self.assertEqual(state["completed_batches"], 4)
        self.assertEqual(state["end_date"], "2026-12-09")

    def test_stale_shard_blocks_complete(self):
        parts = [self.make_part(i, end=("2026-12-03" if i == 2 else "2026-12-09"),
                                stocks=(350 if i < 3 else 48)) for i in range(4)]
        state = calculate_manifest_state({"parts": parts}, self.path, 1098, "2026-12-09")
        self.assertFalse(state["all_batches_complete"])
        self.assertEqual(state["completed_batches"], 3)

    def test_file_missing_even_if_manifest_claims_complete(self):
        part = {"batch": 0, "file": "missing.jsonl.gz", "stocks": 350,
                "rows": 350, "data_end_date": "2026-12-09"}
        self.assertFalse(batch_is_valid(0, {"parts": [part]}, self.path, "2026-12-09", 350))

    def test_duplicate_stock_date_invalid(self):
        file = self.path / "part-000.jsonl.gz"
        with gzip.open(file, "wt", encoding="utf-8") as fh:
            row = {"stock_id": "2330", "date": "2026-12-09"}
            fh.write(json.dumps(row)+"\n"+json.dumps(row)+"\n")
        part = {"batch": 0, "file": file.name, "stocks": 1, "rows": 2, "data_end_date": "2026-12-09"}
        self.assertFalse(batch_is_valid(0, {"parts": [part]}, self.path, "2026-12-09", 1))

if __name__ == "__main__":
    unittest.main()
