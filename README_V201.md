# Taiwan Stock AI Dashboard V2.0.1

V2.0.1 introduces the ECC-inspired engineering standard and quality gates while keeping V1.9.9 outputs isolated.

## Engineering standard
Read `ECC_ENGINEERING_STANDARD_V1.md` before making changes. Required lifecycle: Plan → Research → Test → Implement → Review → Verify → Record.

## Current scope
- Hardened candidate-only instrument screening.
- Explicitly label unverified security type as `common_stock_candidate`.
- Mark sector groups below five stocks as `樣本不足`.
- Report classification and coverage limitations instead of implying full market coverage.

## Known gaps
- TPEx historical daily bars are not yet ingested into the retained history archive.
- The candidate screen is not an official security master.
- Latest market universe still marks 20-session liquidity as pending until validated historical data is joined.
- Live API and GitHub Actions verification must be performed in the cloud after upload.

## Run tests locally
```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python -m py_compile engines/v2_market_data.py engines/build_sector_rankings_v2.py
node --check app.js
node --check sw.js
node --check supabase-config.js
```
