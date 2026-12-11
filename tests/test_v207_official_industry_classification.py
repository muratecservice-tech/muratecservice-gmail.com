import unittest

from build_industry_strength import parse_official_industry_rows


class OfficialIndustryClassificationTests(unittest.TestCase):
    def test_parse_official_twse_rows(self):
        rows = [
            {"公司代號": "2330", "公司名稱": "台積電", "產業別": "24"},
            {"公司代號": "2317", "公司名稱": "鴻海", "產業別": "其他電子業"},
            {"公司代號": "020000", "公司名稱": "ETF測試", "產業別": "00"},
            {"公司代號": "2454", "公司名稱": "聯發科", "產業別": ""},
        ]
        self.assertEqual(
            parse_official_industry_rows(rows),
            {"2330": "24", "2317": "其他電子業"},
        )

    def test_reject_invalid_payload(self):
        self.assertEqual(parse_official_industry_rows({"data": []}), {})
        self.assertEqual(parse_official_industry_rows(None), {})

    def test_accept_supported_official_aliases(self):
        rows = [{"公司代碼": "2303", "產業類別": "24"},
                {"證券代號": "3711", "產業類別名稱": "半導體業"}]
        self.assertEqual(
            parse_official_industry_rows(rows),
            {"2303": "24", "3711": "半導體業"},
        )


if __name__ == "__main__":
    unittest.main()
