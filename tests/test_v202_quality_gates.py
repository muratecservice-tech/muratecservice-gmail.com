import unittest
from engines.build_sector_rankings_v2 import sample_quality, bounded_money_growth_score

class V202QualityGateTests(unittest.TestCase):
    def test_industry_sample_thresholds(self):
        self.assertEqual(sample_quality(4), ('insufficient', '樣本不足'))
        self.assertEqual(sample_quality(7), ('low_sample', '低樣本觀察'))
        self.assertEqual(sample_quality(10), ('usable', '正式觀察'))

    def test_extreme_money_growth_is_bounded_for_score(self):
        # Extreme positive/negative values cannot dominate beyond the configured cap.
        self.assertEqual(bounded_money_growth_score(10000), bounded_money_growth_score(300))
        self.assertEqual(bounded_money_growth_score(-10000), bounded_money_growth_score(-200))
        self.assertGreater(bounded_money_growth_score(300), bounded_money_growth_score(-200))

if __name__ == '__main__':
    unittest.main()
