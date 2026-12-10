import importlib
import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

class V203ClassificationTests(unittest.TestCase):
    def test_repository_root_helper_import_is_available(self):
        spec = importlib.util.spec_from_file_location("v203_engine", ROOT / "engines" / "build_sector_rankings_v2.py")
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        self.assertIn(str(ROOT), sys.path)
        helper = importlib.import_module("build_industry_strength")
        self.assertTrue(callable(helper.fetch_official_industry_map))

    def test_unclassified_bucket_is_not_ranked_as_industry(self):
        spec = importlib.util.spec_from_file_location("v203_engine_test", ROOT / "engines" / "build_sector_rankings_v2.py")
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        groups = {"半導體業": [1, 2], "未分類": [3, 4]}
        ranked = engine.rankable_industry_groups(groups)
        self.assertEqual(list(ranked), ["半導體業"])
        self.assertEqual(ranked["半導體業"], [1, 2])

if __name__ == "__main__":
    unittest.main()
