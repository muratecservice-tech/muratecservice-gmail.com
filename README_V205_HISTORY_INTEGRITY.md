# V2.0.5 Historical Data Integrity

## Completion rule
The history manifest is complete only if every expected batch index from `0` through `ceil(TWSE_stock_count / 350)-1` has:
- its actual gzip shard file,
- a parseable gzip/JSONL stream,
- no duplicate `(stock_id, date)` keys,
- a row count matching the manifest,
- the expected number of distinct stock IDs,
- a per-shard `data_end_date` at or beyond the latest market snapshot date.

A missing batch, missing file, corrupt gzip, duplicate key, row-count mismatch, stock-coverage mismatch, or stale watermark blocks completion.

## Recovery behavior
- Missing/corrupt shard: fetch from the manifest's historical `start_date`.
- Existing shard: fetch from its own `data_end_date + 1`.
- Legacy shard without per-shard watermark: use the prior manifest global `end_date + 1`; if no valid watermark exists, rebuild from the historical start.
- HTTP 402 quota: no partial shard is published; the next hourly run retries.
- Any per-stock download errors: the shard is not published.

## Workflow
`history-backfill.yml` commits the newly written shard and manifest for both `published` and `complete` outcomes. Only after all shards validate and the workflow reports `complete` does it run the V2.0.5 ranking engine and publish `sector_rankings.json` plus `history_integrity_report.json`. V1 canonical ranking refresh remains in its existing path.

## Important limitations
- FinMind API retrieval and GitHub Actions cloud execution require the repository's `FINMIND_TOKEN` secret and were not run locally.
- The integrity check verifies each shard against expected distinct-stock count and its own records; it does not independently prove that FinMind returned every expected trading session for every symbol. The V2 engine's observed-session gate remains an additional check.
- TPEx historical backfill remains separate and is not claimed complete.
