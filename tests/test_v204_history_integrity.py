import unittest
from datetime import date, timedelta
from engines.build_sector_rankings_v2 import (
    score_stock, validate_history_integrity
)

class V204HistoryIntegrityTests(unittest.TestCase):
    def setUp(self):
        end = date(2026, 12, 9)
        self.dates = [(end - timedelta(days=90-i)).isoformat() for i in range(91)]
        self.series = {
            d: (100 + i * 0.2, 40_000_000)
            for i, d in enumerate(self.dates)
        }

    def test_stale_manifest_blocks_scoring(self):
        report = validate_history_integrity({'2330': self.series},
            {'end_date': '2026-12-03'}, '2026-12-09')
        self.assertEqual(report['status'], 'BLOCKED_STALE_ARCHIVE')

    def test_missing_session_excludes_symbol_without_blocking_archive(self):
        broken = dict(self.series)
        broken.pop(self.dates[-10])
        report = validate_history_integrity({'2330': broken, '2317': self.series},
            {'end_date': '2026-12-09'}, '2026-12-09')
        self.assertEqual(report['status'], 'PASS')
        self.assertEqual(report['symbols_missing_sessions'], 1)
        self.assertEqual(report['symbols_excluded_due_to_gaps'], 1)
        self.assertIsNone(score_stock('2330', '台積電', '半導體', broken, '2026-12-09', report['required_sessions']))

    def test_complete_history_passes(self):
        report = validate_history_integrity({'2330': self.series},
            {'end_date': '2026-12-09'}, '2026-12-09')
        self.assertEqual(report['status'], 'PASS')

    def test_score_uses_exact_expected_sessions(self):
        expected = self.dates[-61:]
        broken = dict(self.series)
        broken.pop(expected[-8])
        self.assertIsNone(score_stock('2330','台積電','半導體',broken,
            '2026-12-09', expected))

    def test_chase_penalty_is_applied(self):
        # Sharp recent run-up should incur an explicit short-term heat penalty.
        values = {}
        for i, d in enumerate(self.dates):
            close = 100 if i < 86 else [105, 110, 116, 123, 130][i-86]
            values[d] = (close, 50_000_000)
        item = score_stock('2330','台積電','半導體',values,
            '2026-12-09', self.dates[-61:])
        self.assertIsNotNone(item)
        self.assertGreater(item['heat_penalty'], 0)
        self.assertLess(item['short_score'], 100)

if __name__ == '__main__':
    unittest.main()
