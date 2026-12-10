import unittest
from engines.build_sector_rankings_v2 import score_stock, clamp

class SectorRankingTests(unittest.TestCase):
    def setUp(self):
        self.date='2026-12-09'
        self.series={}
        from datetime import date, timedelta
        end=date(2026,12,9)
        for i in range(70):
            d=(end-timedelta(days=69-i)).isoformat()
            close=100+i*.5
            self.series[d]=(close, 2_000_000)

    def test_20d_liquidity_gate(self):
        self.assertIsNone(score_stock('2330','台積電','半導體',self.series,self.date))

    def test_eligible_stock_scored(self):
        s={k:(v[0], 40_000_000) for k,v in self.series.items()}
        # Use >= NT$30M average daily value.
        item=score_stock('2330','台積電','半導體',s,self.date)
        self.assertIsNotNone(item)
        self.assertGreaterEqual(item['avg20_trading_value'],30_000_000)
        self.assertTrue(0 <= item['short_score'] <= 100)
        self.assertTrue(0 <= item['swing_score'] <= 100)

    def test_clamp(self):
        self.assertEqual(clamp(120),100)
        self.assertEqual(clamp(-1),0)

if __name__=='__main__': unittest.main()
