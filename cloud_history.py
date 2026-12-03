\
#!/usr/bin/env python3
"""Download one TWSE history shard from FinMind in GitHub Actions.
Requires FINMIND_TOKEN in Actions secrets. Each batch is limited to 350 stocks
so it stays below FinMind's documented 600 requests/hour token limit.
"""
import os, json, time, gzip, io, sys
from pathlib import Path
from datetime import date, timedelta, datetime, timezone
import requests

API = "https://api.finmindtrade.com/api/v4/data"
LATEST = Path("data/latest.json")
HISTORY = Path("data/history")
BATCH_SIZE = 350
START_DATE = (date.today() - timedelta(days=1100)).isoformat()
END_DATE = date.today().isoformat()


def main():
    token = os.environ.get("FINMIND_TOKEN", "").strip()
    if not token:
        raise SystemExit("Missing FINMIND_TOKEN. Add it in Repository Settings > Secrets and variables > Actions.")
    batch = int(os.environ.get("BATCH_INDEX", "0"))
    if batch not in range(4):
        raise SystemExit("BATCH_INDEX must be 0, 1, 2, or 3")
    if not LATEST.exists():
        raise SystemExit("data/latest.json is missing. Run Daily TWSE close snapshot first.")
    pack = json.loads(LATEST.read_text(encoding="utf-8"))
    universe = pack.get("universe") or []
    stocks = [x for x in universe if x.get("market_type") == "twse" and str(x.get("stock_id", "")).isdigit()]
    stocks.sort(key=lambda x: str(x["stock_id"]))
    start = batch * BATCH_SIZE
    selected = stocks[start:start+BATCH_SIZE]
    if not selected:
        raise SystemExit(f"No stocks in batch {batch}; universe has {len(stocks)} rows")

    HISTORY.mkdir(parents=True, exist_ok=True)
    out_path = HISTORY / f"part-{batch:03d}.jsonl.gz"
    session = requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}", "User-Agent": "TaiwanStockAI/1.6.7"})
    total_rows = 0
    errors = []
    with out_path.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
        for idx, stock in enumerate(selected, 1):
            sid = str(stock["stock_id"])
            params = {"dataset": "TaiwanStockPrice", "data_id": sid, "start_date": START_DATE, "end_date": END_DATE}
            last_error = None
            for attempt in range(4):
                try:
                    response = session.get(API, params=params, timeout=45)
                    ctype = response.headers.get("content-type", "")
                    if "json" not in ctype.lower():
                        raise RuntimeError(f"{sid}: non-JSON response HTTP {response.status_code} ({ctype}); {response.text[:120]!r}")
                    payload = response.json()
                    if response.status_code == 402 or str(payload.get("status")) == "402":
                        raise RuntimeError("FinMind quota exceeded (402). Wait at least 60 minutes before running another batch.")
                    if response.status_code != 200 or str(payload.get("status")) != "200":
                        raise RuntimeError(f"{sid}: FinMind HTTP {response.status_code}: {payload.get('msg', payload)}")
                    data = payload.get("data") or []
                    for row in data:
                        try:
                            d = str(row.get("date", ""))[:10]
                            o, h, l, c = (float(row.get(k) or 0) for k in ("open", "max", "min", "close"))
                            if not d or min(o,h,l,c) <= 0: continue
                            item = {"stock_id": sid, "stock_name": stock.get("stock_name", sid), "date": d,
                                    "open": o, "max": h, "min": l, "close": c,
                                    "Trading_Volume": int(float(row.get("Trading_Volume") or 0)),
                                    "Trading_money": float(row.get("Trading_money") or 0)}
                            gz.write((json.dumps(item, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
                            total_rows += 1
                        except (TypeError, ValueError):
                            continue
                    last_error = None
                    break
                except Exception as exc:
                    last_error = str(exc)
                    if "quota exceeded" in last_error.lower():
                        raise SystemExit(last_error)
                    if attempt < 3: time.sleep(5 * (attempt + 1))
            if last_error:
                errors.append({"stock_id": sid, "error": last_error[:300]})
            if idx % 25 == 0 or idx == len(selected):
                print(f"Batch {batch}: {idx}/{len(selected)} stocks, {total_rows} rows")
            time.sleep(0.35)

    if errors:
        # Do not publish a partial shard as complete. Keep diagnostics in the Actions log.
        for err in errors[:30]: print(f"FAILED {err['stock_id']}: {err["error"]}")
        (HISTORY / f"errors-{batch:03d}.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding="utf-8")
        raise SystemExit(f"Batch {batch} has {len(errors)} failed stocks; see the Actions log")

    manifest_path = HISTORY / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {
        "version": "1.6.7", "start_date": START_DATE, "end_date": END_DATE, "batch_size": BATCH_SIZE,
        "total_stocks": len(stocks), "parts": []}
    part = {"batch": batch, "file": f"part-{batch:03d}.jsonl.gz", "stocks": len(selected), "rows": total_rows,
            "updated_at": datetime.now(timezone.utc).isoformat()}
    manifest["parts"] = [p for p in manifest.get("parts", []) if p.get("batch") != batch] + [part]
    manifest["parts"].sort(key=lambda p: p["batch"])
    manifest["start_date"] = START_DATE; manifest["end_date"] = END_DATE; manifest["total_stocks"] = len(stocks)
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Published history shard {batch}: {len(selected)} stocks, {total_rows} bars, {out_path.stat().st_size} compressed bytes")

if __name__ == "__main__":
    main()
