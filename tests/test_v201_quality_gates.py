import unittest
from engines.v2_market_data import is_common_stock, normalize_row, build_universe
from engines.build_sector_rankings_v2 import INDUSTRY_CODES

class V201QualityGateTests(unittest.TestCase):
    def test_four_digit_common_stock_candidate(self):
        self.assertTrue(is_common_stock('2330', '台積電'))
        self.assertTrue(is_common_stock('6488', '環球晶'))

    def test_non_equity_name_exclusions(self):
        for code, name in [
            ('0050', '元大台灣50'), ('006208', '富邦台50'),
            ('00679B', '元大美債20年'), ('020000', '富邦特選蘋果N'),
            ('715774', '元債20群益64購01'), ('2330', '台積電特別股'),
        ]:
            self.assertFalse(is_common_stock(code, name), (code, name))

    def test_universe_is_candidate_not_certified_stock(self):
        rows = [{'stock_id':'2330','stock_name':'台積電','market':'twse','date':'2026-12-09','trading_value':100000000}]
        result = build_universe(rows)
        self.assertEqual(result[0]['instrument_type'], 'common_stock_candidate')
        self.assertFalse(result[0]['eligible_for_scoring'])
        self.assertEqual(result[0]['liquidity_filter'], 'pending_20d_average')

    def test_industry_map_has_known_sector(self):
        self.assertEqual(INDUSTRY_CODES['24'], '半導體業')

if __name__ == '__main__':
    unittest.main()
