# V2.0.4 — Strict Historical Data Integrity

## What changed
1. `cloud_history.py` no longer treats the existence of a shard as proof that it is current.
2. Automatic history workflow finds the oldest stale shard and incrementally downloads from that shard's own `data_end_date + 1` through the latest market date.
3. New rows are merged with existing shard rows by `(stock_id, date)`; reruns replace same-key rows and do not duplicate history.
4. `manifest.json` stores a per-shard `data_end_date`; global `end_date` advances only to the minimum verified shard watermark.
5. V2 scoring checks archive watermark and requires each scored symbol to contain every one of the latest 61 observed market sessions.
6. Missing sessions, stale archive, or insufficient calendar data blocks all official V2 scores. No older bar is substituted for a missing trading session.
7. Short/swing scores use bounded component normalization; short score includes explicit overheat deductions based on 5-session return and MA20 deviation.
8. Tie-break order is score descending, heat penalty ascending, 20-session average turnover descending, then symbol ascending.
9. Publishes `data/v2/history_integrity_report.json` and exposes integrity status in the frontend.

## Important calendar limitation
The current project does not contain a standalone official exchange trading-calendar dataset. Per-symbol session completeness is checked against the union of observed market dates across the retained TWSE history shards plus the latest snapshot date. This catches a symbol missing a date that other instruments have, and the archive watermark catches the current 12/03-to-12/09 staleness. It cannot independently detect a date missing from every instrument simultaneously. A dedicated official exchange-calendar source remains a required follow-up before claiming full calendar certification.

## Recovery process
- Add `FINMIND_TOKEN` to GitHub Actions secrets (existing requirement).
- Run `TWSE historical backfill` with `auto`, or let the hourly schedule run.
- Each successful run refreshes one stale shard and merges the new bars.
- Repeat until all shard `data_end_date` values reach the latest official trade date.
- The V2.0.4 engine then runs. If any stock is missing one of the latest 61 observed market sessions, it is excluded; if the global archive watermark is stale, all formal rankings are blocked.
- Review `data/v2/history_integrity_report.json` and `data/v2/sector_rankings.json` before re-enabling selection use.

## Validation labels
- PASS: executed and passed.
- FAIL: executed and failed.
- NOT RUN: not executed.
- BLOCKED: external data, credentials, or dependency unavailable.
