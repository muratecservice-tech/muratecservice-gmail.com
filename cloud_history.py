#!/usr/bin/env python3
"""Incremental, fail-closed TWSE historical shard backfill for GitHub Actions."""
import os
import json
import time
import gzip
import tempfile
from pathlib import Path
from datetime import date, timedelta, datetime, timezone
import requests

API = "https://api.finmindtrade.com/api/v4/data"
LATEST = Path("data/latest.json")
HISTORY = Path("data/history")
BATCH_SIZE = 350
START_DATE = (date.today() - timedelta(days=1100)).isoformat()
END_DATE = date.today().isoformat()


def set_output(name, value):
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as fh:
            fh.write(f"{name}={value}\n")


def expected_batch_count(stock_count, batch_size=BATCH_SIZE):
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    return (stock_count + batch_size - 1) // batch_size


def batch_is_valid(batch, manifest, history_dir, target_end, expected_stocks=None):
    """A shard is complete only if metadata AND the actual gzip file agree."""
    part = next((p for p in manifest.get("parts", [])
                 if str(p.get("batch")) == str(batch)), None)
    if not part:
        return False
    path = Path(history_dir) / str(part.get("file") or f"part-{batch:03d}.jsonl.gz")
    if not path.is_file() or str(part.get("data_end_date") or "") < target_end:
        return False
    try:
        seen = set()
        stock_ids = set()
        count = 0
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line)
                key = (str(row.get("stock_id")), str(row.get("date")))
                if not all(key) or key in seen:
                    return False
                seen.add(key)
                stock_ids.add(key[0])
                count += 1
        if count != int(part.get("rows", -1)):
            return False
        if expected_stocks is not None and len(stock_ids) != expected_stocks:
            return False
        if expected_stocks is not None and int(part.get("stocks", -1)) != expected_stocks:
            return False
        return True
    except Exception:
        return False


def calculate_manifest_state(manifest, history_dir, stock_count, target_end, batch_size=BATCH_SIZE):
    """Compute completion against every expected batch; missing batches fail closed."""
    count = expected_batch_count(stock_count, batch_size)
    parts = {int(p["batch"]): p for p in manifest.get("parts", [])
             if str(p.get("batch", "")).isdigit()}
    statuses = []
    watermarks = []
    for batch in range(count):
        expected = min(batch_size, stock_count - batch * batch_size)
        ok = batch_is_valid(batch, manifest, history_dir, target_end, expected)
        statuses.append(ok)
        part = parts.get(batch)
        watermarks.append(str(part.get("data_end_date") or "1900-01-01")
                          if part and ok else "1900-01-01")
    complete = bool(count) and all(statuses)
    return {
        "expected_batches": count,
        "completed_batches": sum(statuses),
        "all_batches_complete": complete,
        "end_date": min(watermarks) if complete else "1900-01-01",
        "batch_status": statuses,
    }


def load_manifest():
    path = HISTORY / "manifest.json"
    if path.exists():
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                return value
        except Exception:
            print("::warning::manifest.json unreadable; rebuilding metadata after successful batch")
    return {"version": "2.0.5", "start_date": START_DATE, "end_date": "1900-01-01",
            "batch_size": BATCH_SIZE, "total_stocks": 0, "parts": []}


def read_rows(path):
    rows = {}
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            for line in fh:
                row = json.loads(line)
                key = (str(row["stock_id"]), str(row["date"]))
                rows[key] = row
    return rows


def write_rows_atomic(path, rows):
    fd, name = tempfile.mkstemp(prefix=path.stem + "-", suffix=".tmp", dir=path.parent)
    os.close(fd)
    tmp = Path(name)
    try:
        with tmp.open("wb") as raw:
            with gzip.GzipFile(fileobj=raw, mode="wb", mtime=0) as gz:
                for key in sorted(rows):
                    gz.write((json.dumps(rows[key], ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8"))
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def fetch_batch(selected, start_date, end_date, token, session=None):
    session = session or requests.Session()
    session.headers.update({"Authorization": f"Bearer {token}", "User-Agent": "TaiwanStockAI/2.0.5"})
    rows = {}
    errors = []
    quota_hit = False
    for idx, stock in enumerate(selected, 1):
        sid = str(stock["stock_id"])
        params = {"dataset": "TaiwanStockPrice", "data_id": sid,
                  "start_date": start_date, "end_date": end_date}
        last_error = None
        for attempt in range(3):
            try:
                response = session.get(API, params=params, timeout=45)
                try:
                    payload = response.json()
                except ValueError:
                    payload = {}
                if response.status_code == 402 or str(payload.get("status")) == "402":
                    quota_hit = True
                    last_error = "FinMind quota exceeded (402)"
                    break
                if response.status_code == 429:
                    last_error = "FinMind rate limited (429)"
                    if attempt < 2:
                        time.sleep(20 * (attempt + 1))
                        continue
                    break
                if response.status_code != 200 or str(payload.get("status")) != "200":
                    last_error = f"HTTP {response.status_code}: {payload.get('msg', response.text[:200])}"
                    if response.status_code >= 500 and attempt < 2:
                        time.sleep(10 * (attempt + 1))
                        continue
                    break
                for row in payload.get("data") or []:
                    try:
                        d = str(row.get("date", ""))[:10]
                        o, h, lo, c = (float(row.get(k) or 0) for k in ("open", "max", "min", "close"))
                        if len(d) != 10 or min(o, h, lo, c) <= 0:
                            continue
                        item = {"stock_id": sid, "stock_name": stock.get("stock_name", sid), "date": d,
                                "open": o, "max": h, "min": lo, "close": c,
                                "Trading_Volume": int(float(row.get("Trading_Volume") or 0)),
                                "Trading_money": float(row.get("Trading_money") or 0)}
                        rows[(sid, d)] = item
                    except (TypeError, ValueError):
                        continue
                last_error = None
                break
            except requests.RequestException as exc:
                last_error = str(exc)
                if attempt < 2:
                    time.sleep(5 * (attempt + 1))
        if quota_hit:
            break
        if last_error:
            errors.append({"stock_id": sid, "error": last_error[:300]})
        if idx % 25 == 0 or idx == len(selected):
            print(f"{idx}/{len(selected)} stocks; fetched {len(rows)} bars")
        time.sleep(0.35)
    return rows, errors, quota_hit


def main():
    token = os.environ.get("FINMIND_TOKEN", "").strip()
    if not token:
        raise SystemExit("Missing FINMIND_TOKEN. Add it in Repository Settings > Secrets and variables > Actions.")
    if not LATEST.exists():
        raise SystemExit("data/latest.json is missing. Run Daily TWSE close snapshot first.")
    pack = json.loads(LATEST.read_text(encoding="utf-8"))
    stocks = [x for x in (pack.get("universe") or [])
              if x.get("market_type") == "twse" and str(x.get("stock_id", "")).isdigit()]
    stocks.sort(key=lambda x: str(x["stock_id"]))
    if not stocks:
        raise SystemExit("TWSE stock universe is empty.")
    HISTORY.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    target_end = str(pack.get("trade_date") or END_DATE)[:10]
    count = expected_batch_count(len(stocks))
    requested = os.environ.get("BATCH_INDEX", "auto").strip().lower()
    history_start = str(manifest.get("start_date") or START_DATE)

    if requested in ("", "auto"):
        batch = next((i for i in range(count)
                      if not batch_is_valid(i, manifest, HISTORY, target_end,
                                            min(BATCH_SIZE, len(stocks) - i * BATCH_SIZE))), None)
        if batch is None:
            state = calculate_manifest_state(manifest, HISTORY, len(stocks), target_end)
            manifest.update(state)
            manifest["version"] = "2.0.5"
            (HISTORY / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            set_output("result", "already_complete")
            print(f"All {count} shards were already verified through {target_end}; no new batch was needed.")
            return
    else:
        try:
            batch = int(requested)
        except ValueError:
            raise SystemExit("BATCH_INDEX must be auto or a valid batch index")
        if batch < 0 or batch >= count:
            raise SystemExit(f"BATCH_INDEX must be between 0 and {count - 1}")

    selected = stocks[batch * BATCH_SIZE:(batch + 1) * BATCH_SIZE]
    final_path = HISTORY / f"part-{batch:03d}.jsonl.gz"
    existing = next((p for p in manifest.get("parts", []) if int(p.get("batch", -1)) == batch), None)

    # Missing metadata OR missing/corrupt file requires a full historical rebuild.
    valid_existing = existing is not None and final_path.is_file()
    if valid_existing:
        try:
            read_rows(final_path)
        except Exception:
            valid_existing = False
    if valid_existing:
        # Legacy manifests may not have per-shard watermarks. In that case,
        # the old global watermark is the best available checkpoint; if absent,
        # rebuild the shard from the full history start.
        last_date = str(existing.get("data_end_date") or manifest.get("end_date") or "1900-01-01")
        try:
            fetch_start = (date.fromisoformat(last_date) + timedelta(days=1)).isoformat()
        except ValueError:
            fetch_start = history_start
        if last_date <= "1900-01-01":
            fetch_start = history_start
    else:
        fetch_start = history_start
    if fetch_start > target_end:
        fetch_start = target_end

    new_rows, errors, quota_hit = fetch_batch(selected, fetch_start, target_end, token)
    if quota_hit:
        set_output("result", "quota_wait")
        print("::warning::FinMind quota exceeded; no partial shard was published.")
        return
    if errors:
        for err in errors[:30]:
            print(f"FAILED {err['stock_id']}: {err['error']}")
        raise SystemExit(f"Batch {batch} failed for {len(errors)} stocks; no shard published.")

    # Reconcile against the exact current batch membership. The listed
    # universe can shrink between runs; retaining removed symbols would make
    # a shard fail its own expected-stock-count check forever.
    selected_ids = {str(stock["stock_id"]) for stock in selected}
    merged = read_rows(final_path) if valid_existing else {}
    merged = {key: row for key, row in merged.items() if key[0] in selected_ids}
    merged.update(new_rows)
    write_rows_atomic(final_path, merged)
    part = {"batch": batch, "file": final_path.name, "stocks": len(selected),
            "rows": len(merged), "data_start_date": history_start,
            "data_end_date": target_end, "updated_at": datetime.now(timezone.utc).isoformat()}
    parts = [p for p in manifest.get("parts", []) if int(p.get("batch", -1)) != batch]
    parts.append(part)
    parts.sort(key=lambda p: int(p["batch"]))
    manifest["parts"] = parts
    state = calculate_manifest_state(manifest, HISTORY, len(stocks), target_end)
    manifest.update(state)
    manifest.update({"version": "2.0.5", "start_date": history_start,
                     "target_end_date": target_end, "batch_size": BATCH_SIZE,
                     "total_stocks": len(stocks),
                     "updated_at": datetime.now(timezone.utc).isoformat()})
    (HISTORY / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    set_output("result", "complete" if state["all_batches_complete"] else "published")
    set_output("batch", batch)
    print(f"Published shard {batch}: {len(selected)} stocks, {len(new_rows)} new bars; "
          f"{state['completed_batches']}/{state['expected_batches']} shards verified.")


if __name__ == "__main__":
    main()
