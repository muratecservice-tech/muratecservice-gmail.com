# Taiwan Stock AI Dashboard V2.0 — Sector Ranking Edition

V2.0 is an additive upgrade. Existing V1.9.9 ranking outputs and scoring logic are retained.

## New capabilities
- TWSE + TPEx current-day market snapshot and validation foundation (`engines/v2_market_data.py`).
- Two-layer sector ranking: overall sector strength and stock ranking within each sector (`engines/build_sector_rankings_v2.py`).
- Separate short-term and swing rankings within each sector.
- Hard liquidity gate: at least NT$30 million 20-session average trading value.
- New dashboard section in the Global / Industry view.

## Ranking design
Sector strength is a separate 100-point model using up-breadth (25%), relative 20-session strength (20%), trading-value growth (15%), moving-average trend (20%), average short score (10%), and average swing score (10%). The stock scores are relative V2 scores for comparison inside each sector; they do not replace V1.9.9 scores.

## Important data coverage
The existing retained historical archive currently contains TWSE history. Phase 1 adds current-day TPEx snapshots, but TPEx historical daily bars have not yet been built into the retained archive. Therefore V2.0 currently scores TWSE stocks only and explicitly reports TPEx historical scoring as pending. The dashboard does not silently combine incomplete TPEx history with TWSE rankings. Full TWSE + TPEx ranking requires a completed TPEx historical backfill.

## Build / test
```bash
python -m unittest discover -s tests -p 'test_v2_*.py' -v
python engines/v2_market_data.py --fixture --min-rows 2
python engines/build_sector_rankings_v2.py
```

The GitHub Actions workflow runs validation, updates the official TWSE/TPEx current-day snapshot, fetches official TWSE industry classifications where available, builds the V2.0 sector model, and publishes only `data/v2/*.json`. It does not overwrite `data/ranking.json` or other V1.9.9 ranking files.
