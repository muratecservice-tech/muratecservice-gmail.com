import unittest
from datetime import date, timedelta

from engines.build_sector_rankings_v2 import validate_history_integrity, score_stock


class SnapshotBridgeIntegrityTests(unittest.TestCase):
    def setUp(self):
        end = date(2026, 12, 11)
        self.sessions = [(end - timedelta(days=60-i)).isoformat() for i in range(61)]
        self.target = self.sessions[-1]
        self.history_end = self.sessions[-2]
        self.manifest = {
            "end_date": self.history_end,
            "all_batches_complete": True,
            "expected_batches": 4,
            "completed_batches": 4,
        }
        self.series = {
            "2330": {d: (100 + i, 40_000_000) for i, d in enumerate(self.sessions)},
            "2317": {d: (100 + i, 40_000_000) for i, d in enumerate(self.sessions)},
        }
        # Simulate one older missing market session for one symbol.
        del self.series["2317"][self.sessions[20]]

    def test_verified_official_snapshot_bridges_final_session(self):
        result = validate_history_integrity(
            self.series, self.manifest, self.target, 61,
            snapshot_stock_ids={str(i) for i in range(300)}
        )
        self.assertTrue(result["snapshot_bridge"])
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["status_detail"], "PASS_WITH_SYMBOL_EXCLUSIONS")
        self.assertEqual(result["symbols_missing_sessions"], 1)
        self.assertEqual(result["required_sessions"][-1], self.target)

    def test_symbol_with_gap_is_excluded_but_complete_symbol_scores(self):
        result = validate_history_integrity(
            self.series, self.manifest, self.target, 61,
            snapshot_stock_ids={str(i) for i in range(300)}
        )
        required = result["required_sessions"]
        self.assertIsNotNone(score_stock("2330", "台積電", "半導體", self.series["2330"], self.target, required))
        self.assertIsNone(score_stock("2317", "鴻海", "其他電子", self.series["2317"], self.target, required))

    def test_snapshot_below_minimum_does_not_bridge(self):
        result = validate_history_integrity(
            self.series, self.manifest, self.target, 61,
            snapshot_stock_ids={"2330"}
        )
        self.assertEqual(result["status"], "BLOCKED_STALE_ARCHIVE")
        self.assertFalse(result["snapshot_bridge"])

    def test_incomplete_manifest_does_not_bridge(self):
        manifest = dict(self.manifest, all_batches_complete=False)
        result = validate_history_integrity(
            self.series, manifest, self.target, 61,
            snapshot_stock_ids={str(i) for i in range(300)}
        )
        self.assertEqual(result["status"], "BLOCKED_STALE_ARCHIVE")
        self.assertFalse(result["snapshot_bridge"])

    def test_archive_watermark_must_match_actual_last_archived_session(self):
        manifest = dict(self.manifest, end_date="2026-12-09")
        result = validate_history_integrity(
            self.series, manifest, self.target, 61,
            snapshot_stock_ids={str(i) for i in range(300)}
        )
        self.assertEqual(result["status"], "BLOCKED_STALE_ARCHIVE")
        self.assertFalse(result["snapshot_bridge"])


if __name__ == "__main__":
    unittest.main()
