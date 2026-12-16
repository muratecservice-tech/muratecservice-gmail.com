# 股市全景監控中心 V1.0 — Integration Specification

## Scope
Add an additive `monitor` view to the existing Taiwan Stock AI Dashboard. Preserve V1.9.17 / V1 legacy ranking, IndexedDB stores, V2 selection engine, and existing personal watchlist data. The new monitor watchlists are separately stored in localStorage under `twstock_market_monitor_v1`.

## Six modules
1. Index monitor: TAIEX, TPEx OTC index, and TX near-month futures after-hours session. Always display source, trading date, session, and update time separately.
2. Market chips: foreign investors, investment trusts, dealers, margin balance and short balance. A financing maintenance ratio is displayed only after the stock-level collateral-value / financing-balance calculation and units are validated. Margin balance must never be mislabeled as maintenance ratio.
3. Market risk gauge: descriptive 0–100 risk score with factor breakdown and data freshness. Proposed factors: index trend, advance/decline breadth, MA20/MA60 breadth, institutional net flow, margin leverage/maintenance estimate, and volatility. Missing factors are omitted and weights renormalized; score is blocked if core market data is stale.
4. Stock monitor list: separate from existing V1 watchlist; three views for fundamentals, chips and technicals. Stock details are read from the published monitor data package.
5. ETF monitor: market price, NAV, premium/discount, distribution history, constituents and holding weights. Each field carries its own effective date/source. Constituents and weights are not inferred from price or ETF name.
6. Daily batch: one cloud data package, scheduled at 22:00 Asia/Taipei (14:00 UTC) on weekdays. Mobile pages read the single published JSON package rather than making per-card API calls.

## Official data-source references
- TWSE OpenAPI: https://openapi.twse.com.tw/ (TAIEX history, market statistics, institutional trading, margin data).
- TPEx OpenAPI: https://www.tpex.org.tw/openapi/ (OTC index history, OTC market quotes, margin and market data).
- TAIFEX OpenAPI: https://openapi.taifex.com.tw/ (DailyMarketReportFut; select TX contract and TradingSession=盤後).
- ETF NAV / premium-discount: TWSE e添富 and MOPS daily fund NAV; fund issuers remain the authoritative source for product-level disclosures.
- ETF holdings / distributions: fund issuer ETF pages and SITCA ETF information hub.

## Night-session timing
The TX night session normally continues until 05:00 Taiwan time. A 22:00 batch cannot represent the final night-session close. The 22:00 package must label the futures field as the latest available after-hours snapshot/official publication and retain its actual session date/time. If no verified current-session snapshot is available from the official feed, display the last published night-session close with its date and mark it stale/previous session; never fabricate a live quote.

## Data contract
Frontend reads `data/market_monitor.json`. Required top-level keys:
- `meta`: batch_id, published_at, trade_date, schedule_status, sources[].
- `indices`: `taiex`, `tpex`, `txf` records with status, close, change, change_pct, trade_date, updated_at, source, session.
- `chips`: trade_date, institutional {foreign_net, trust_net, dealer_net}, margin {margin_balance, short_balance, maintenance_ratio, ratio_method, ratio_note}.
- `risk`: trade_date, score, label, factors[].
- `stocks`: keyed by stock ID; fundamental, chip, technical maps plus source and trade_date.
- `etf`: trade_date and items keyed by ETF code; market_price, NAV, premium_discount_pct, latest_distribution, holdings[] and per-field dates/sources.

Unavailable source data must be null and its source status must be NOT RUN / BLOCKED / STALE, not a guessed number. All values must preserve original units and explicitly document any conversion.

## Current implementation status
- Frontend monitor tab, index selector, market-chip cards, risk gauge, separate stock/ETF lists and data-source status surfaces are added.
- The frontend currently displays honest empty / not-published states until the scheduled official-source collector and its validation tests are deployed.
- No ETF constituents, maintenance ratio, index futures quote, or risk score is fabricated by the frontend.
- Next implementation stage: collector + validation tests + 22:00 workflow, then deploy and verify each source independently.
