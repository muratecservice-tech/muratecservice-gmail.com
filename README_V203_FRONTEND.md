# V2.0.3 Frontend Upgrade

## Purpose
Upgrade the default GitHub Pages interface to a V2-first workstation while retaining the existing V1.9.15.2 screens as legacy modules.

## Navigation
- V2 總覽: date, TWSE scored count, classification coverage, TPEx history status, industry summary, short/swing lists, quality panel.
- 產業強度: industry strength ranking and per-industry short/swing members.
- 全市場 V2: cross-industry short/swing observation lists from the published V2 sector-ranking artifact.
- 舊版總覽 / 舊版 TOP 10: preserved V1 functions.
- Existing entry, chart, watchlist, backtest, other analysis, US/industry rotation and settings views remain.

## Data contract
- Reads `./data/v2/sector_rankings.json` using `cache: no-store`.
- Does not fabricate missing data.
- Excludes `未分類` from formal industry strength ranking and displays classification coverage as a data-quality issue.
- TPEx current snapshot count is shown separately from TPEx historical scoring. TPEx is not mixed into historical scores while its historical bars remain pending.
- Existing V1 IndexedDB, ranking and settings logic are preserved.

## Deployment
Upload the updated `index.html`, `styles.css`, `app.js`, `sw.js`, and `manifest.webmanifest` to the repository root. Keep the V2 engine files and V2 workflow already deployed. Then run GitHub Actions and refresh GitHub Pages; on an installed PWA, close/reopen or refresh after the new service-worker cache version activates.

## Known limitations
The interface can only display what the published `data/v2/sector_rankings.json` contains. The V2.0.2 artifact supplied for the UI currently reports zero classification coverage and TPEx historical scoring pending. The UI will show these as warnings rather than invent industry rankings. The V2.0.3 classification fix must be deployed and run before classification results can be confirmed.
