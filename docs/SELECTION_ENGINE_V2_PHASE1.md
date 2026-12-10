# Taiwan Stock AI Selection Engine 2.0 — Phase 1

## Scope
This is an additive V2 foundation. It preserves V1.9.9 source files, `data/latest.json`, `data/ranking.json`, historical shards, Supabase, IndexedDB and the existing daily workflows.

Phase 1 adds:
- `engines/v2_market_data.py`: normalized TWSE + TPEx daily snapshot collector.
- `data/v2/latest_market.json`: normalized two-market OHLCV/value snapshot.
- `data/v2/universe.json`: ordinary-stock candidate universe, market labels and liquidity eligibility state.
- `data/v2/validation_report.json`: market-date, duplicate-key, OHLC and row-count validation.
- `.github/workflows/selection-engine-v2-phase1.yml`: isolated daily/manual workflow.
- deterministic offline tests in `tests/`.

## Official data endpoints
- TWSE daily market snapshot: `https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL`
- TPEx daily close quotes: `https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes`

TPEx endpoint is listed in the TPEx official OpenAPI catalogue. The live response schema must be monitored; field aliases are intentionally used because source field labels may differ by endpoint revision.

## Universe rules in Phase 1
- Market: TWSE and TPEx.
- Candidate security: numeric 4–6 digit ID and ordinary-stock-like name.
- Excluded name patterns: ETF, ETN, index products, warrants, bonds, beneficiary securities, depositary receipts and preferred shares.
- OHLC must be positive and internally consistent.
- Both markets must report the same trade date; mixed-date snapshots are rejected.
- Duplicate stock IDs across markets are rejected.
- Each market must meet the configured minimum valid-row threshold.

### Important liquidity limitation
The configured NT$30 million threshold is a **20-session average trading value** requirement. Phase 1 does not yet possess a validated, joined 20-session trading-value series for every TWSE and TPEx instrument. Therefore every instrument is marked `pending_20d_average` and `eligible_for_scoring=false`. The latest single-day trading value is never misrepresented as a 20-day average. Phase 2 will join historical daily values and apply the hard filter.

### Important universe limitation
This phase creates an active daily-quote candidate universe, not a complete legal listing master. Instruments with no quote row on the snapshot date may be absent. A dated official TWSE/TPEx security master and status feed are required before claiming full listed/unlisted, suspended, delisted and historical point-in-time coverage.

## Run locally
```bash
python -m unittest discover -s tests -p 'test_v2_*.py' -v
python engines/v2_market_data.py --min-rows 300 --min-avg-value 30000000
```

For offline fixture validation:
```bash
python engines/v2_market_data.py --fixture --min-rows 2
```

## Output schema
`data/v2/latest_market.json` uses `stock_id`, `stock_name`, `market`, `date`, `open`, `high`, `low`, `close`, `volume_shares`, `trading_value`, `transactions`, and `source`.

`data/v2/universe.json` records market membership, ordinary-stock candidate type, latest trading value, the required 20-session average threshold, and eligibility state.

## Deployment
The new workflow is independent of the V1.9.9 daily TWSE workflow. It runs at 17:10 Taiwan time on weekdays and can also be triggered manually. It commits only `data/v2/*.json`. If either official market source is unavailable, incomplete, malformed, or reports a different trade date, the run fails closed and does not publish a mixed snapshot.

## Not yet implemented
- 20-session average liquidity calculation and exclusion.
- Historical point-in-time stock universe and delisted-stock coverage.
- FinMind fundamentals, monthly revenue and institutional flow integration.
- Short/swing V2 scoring and backtesting.
- UI integration.
