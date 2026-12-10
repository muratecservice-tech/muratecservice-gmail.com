import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('v2_market_data',ROOT/'engines'/'v2_market_data.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

class MarketDataTests(unittest.TestCase):
    def test_roc_date(self):
        self.assertEqual(mod.normalize_date('115/12/09'),'2026-12-09')
        self.assertEqual(mod.normalize_date('20261209'),'2026-12-09')
    def test_common_stock_filter(self):
        self.assertTrue(mod.is_common_stock('2330','台積電'))
        self.assertFalse(mod.is_common_stock('0050','元大台灣50 ETF'))
        self.assertFalse(mod.is_common_stock('2330','台積電特別股'))
    def test_ohlc_validation(self):
        good={'Code':'2330','Name':'台積電','Date':'20261209','OpeningPrice':'100','HighestPrice':'110','LowestPrice':'95','ClosingPrice':'105'}
        self.assertIsNotNone(mod.normalize_row(good,'twse'))
        bad=dict(good,HighestPrice='90')
        self.assertIsNone(mod.normalize_row(bad,'twse'))
    def test_tpex_official_english_fields(self):
        # TPEx OpenAPI uses Date / SecuritiesCompanyCode / CompanyName and
        # Open, High, Low, Close rather than the TWSE-style price field names.
        row={
            'Date':'1151209','SecuritiesCompanyCode':'6488','CompanyName':'環球晶',
            'Open':'450.00','High':'455.00','Low':'448.00','Close':'453.00',
            'TradingShares':'1000000','TransactionAmount':'453000000','TransactionNumber':'1200'
        }
        normalized=mod.normalize_row(row,'tpex')
        self.assertIsNotNone(normalized)
        self.assertEqual(normalized['date'],'2026-12-09')
        self.assertEqual(normalized['open'],450.0)
        self.assertEqual(normalized['close'],453.0)
        self.assertEqual(normalized['volume_shares'],1000000.0)
        self.assertEqual(normalized['trading_value'],453000000.0)

    def test_market_date_mismatch_rejected(self):
        a=[{'date':'2026-12-09'}]; b=[{'date':'2026-12-08'}]
        with self.assertRaises(RuntimeError): mod.validate_combined({'twse':a,'tpex':b})
    def test_fixture_parsing(self):
        import json
        data=json.loads((ROOT/'tests/fixtures/market_sample.json').read_text())
        twse,_=mod.normalize_market(data['twse'],'twse',2)
        tpex,_=mod.normalize_market(data['tpex'],'tpex',2)
        self.assertEqual(mod.validate_combined({'twse':twse,'tpex':tpex}),'2026-12-09')
        self.assertEqual(len(mod.build_universe(twse+tpex)),4)

if __name__=='__main__': unittest.main()
