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
    return {"version": "2.0.6", "start_date": START_DATE, "end_date": "1900-01-01",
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
    session.headers.update({"Authorization": f"Bearer {token}", "User-Agent": "TaiwanStockAI/2.0.6"})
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
                        o, h, lo, close = (float(row.get(k) or 0) for k in ("open", "max", "min", "close"))
                        if len(d) != 10 or min(o, h, lo, close) <= 0:
                            continue
                        item = {"stock_id": sid, "stock_name": stock.get("stock_name", sid), "date": d,
                                "open": o, "max": h, "min": lo, "close": close,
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
            break
        if idx % 10 == 0 or idx == len(selected):
            print(f"{idx}/{len(selected)} stocks in this checkpoint chunk; fetched {len(rows)} bars")
        time.sleep(0.35)
    return rows, errors, quota_hit


def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=path.stem + "-", suffix=".tmp", dir=path.parent)
    os.close(fd)
    tmp = Path(name)
    try:
        tmp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def read_checkpoint_rows(path):
    rows = {}
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            row = json.loads(line)
            key = (str(row["stock_id"]), str(row["date"]))
            if key in rows:
                raise ValueError(f"duplicate checkpoint key: {key}")
            rows[key] = row
    return rows


def write_checkpoint_rows(path, rows):
    write_rows_atomic(path, rows)


def shard_matches_universe(path, part, selected):
    """Validate existing shard membership before using its watermark incrementally."""
    try:
        rows = read_rows(path)
        expected = {str(x["stock_id"]) for x in selected}
        actual = {key[0] for key in rows}
        return (actual == expected and len(rows) == int(part.get("rows", -1))
                and int(part.get("stocks", -1)) == len(expected))
    except Exception:
        return False


def checkpoint_paths(batch):
    base = HISTORY / "checkpoints"
    return base / f"batch-{batch:03d}.json", base


def clear_batch_checkpoints(batch):
    _, folder = checkpoint_paths(batch)
    for path in folder.glob(f"batch-{batch:03d}-chunk-*.jsonl.gz"):
        path.unlink(missing_ok=True)
    meta, _ = checkpoint_paths(batch)
    meta.unlink(missing_ok=True)


def load_or_create_checkpoint(batch, selected, target_end, fetch_start, chunk_size):
    import hashlib
    meta_path, _ = checkpoint_paths(batch)
    fingerprint = hashlib.sha256(
        "\n".join(str(x["stock_id"]) for x in selected).encode("utf-8")
    ).hexdigest()
    expected = {
        "version": "2.0.6",
        "batch": batch,
        "target_end_date": target_end,
        "fetch_start_date": fetch_start,
        "chunk_size": chunk_size,
        "universe_sha256": fingerprint,
        "completed_chunks": [],
    }
    if meta_path.exists():
        try:
            saved = json.loads(meta_path.read_text(encoding="utf-8"))
            comparable = ("batch", "fetch_start_date",
                          "chunk_size", "universe_sha256")
            if all(saved.get(k) == expected[k] for k in comparable):
                valid_chunks = []
                for chunk in saved.get("completed_chunks", []):
                    chunk_file = meta_path.parent / f"batch-{batch:03d}-chunk-{int(chunk):03d}.jsonl.gz"
                    if chunk_file.is_file():
                        read_checkpoint_rows(chunk_file)
                        valid_chunks.append(int(chunk))
                saved["completed_chunks"] = sorted(set(valid_chunks))
                return saved
        except Exception as exc:
            print(f"::warning::Checkpoint metadata invalid; rebuilding checkpoint: {exc}")
    clear_batch_checkpoints(batch)
    atomic_json(meta_path, expected)
    return expected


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
            manifest["version"] = "2.0.6"
            (HISTORY / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            set_output("result", "already_complete")
            print(f"All {count} shards were already verified through {target_end}.")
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
    valid_universe_shard = bool(existing and final_path.is_file()
                                and shard_matches_universe(final_path, existing, selected))
    if valid_universe_shard:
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

    chunk_size = 50
    max_stocks_per_run = 250
    chunk_count = expected_batch_count(len(selected), chunk_size)
    checkpoint = load_or_create_checkpoint(batch, selected, target_end, fetch_start, chunk_size)
    # Freeze the checkpoint target date until this shard is assembled. If the
    # daily snapshot advances mid-backfill, the next run completes this same
    # target first; a subsequent incremental pass catches up to the newer date.
    target_end = str(checkpoint["target_end_date"])
    completed = set(checkpoint.get("completed_chunks", []))
    processed_this_run = 0
    quota_hit = False
    fetch_errors = []

    while len(completed) < chunk_count and processed_this_run < max_stocks_per_run:
        chunk = next(i for i in range(chunk_count) if i not in completed)
        chunk_stocks = selected[chunk * chunk_size:(chunk + 1) * chunk_size]
        chunk_rows, errors, hit = fetch_batch(chunk_stocks, fetch_start, target_end, token)
        if hit:
            quota_hit = True
            break
        if errors:
            fetch_errors = errors
            break
        chunk_file = HISTORY / "checkpoints" / f"batch-{batch:03d}-chunk-{chunk:03d}.jsonl.gz"
        write_checkpoint_rows(chunk_file, chunk_rows)
        completed.add(chunk)
        checkpoint["completed_chunks"] = sorted(completed)
        checkpoint["last_completed_chunk"] = chunk
        checkpoint["updated_at"] = datetime.now(timezone.utc).isoformat()
        atomic_json(checkpoint_paths(batch)[0], checkpoint)
        processed_this_run += len(chunk_stocks)
        print(f"Checkpoint saved: batch {batch}, chunk {chunk + 1}/{chunk_count}, "
              f"{len(completed)}/{chunk_count} chunks complete.")
    if quota_hit or fetch_errors:
        if completed:
            set_output("result", "checkpointed_quota" if quota_hit else "checkpointed_error")
            print("::warning::Backfill paused; completed checkpoint chunks are preserved for the next run.")
        elif quota_hit:
            set_output("result", "quota_wait")
            print("::warning::FinMind quota exceeded before a checkpoint chunk completed.")
        else:
            raise SystemExit(f"Batch {batch} failed at stock {fetch_errors[0]['stock_id']}: {fetch_errors[0]['error']}")
        return

    if len(completed) < chunk_count:
        set_output("result", "checkpointed")
        set_output("batch", batch)
        print(f"Saved {len(completed)}/{chunk_count} checkpoint chunks; next run resumes at the next unfinished chunk.")
        return

    merged = read_rows(final_path) if valid_universe_shard else {}
    for chunk in range(chunk_count):
        chunk_file = HISTORY / "checkpoints" / f"batch-{batch:03d}-chunk-{chunk:03d}.jsonl.gz"
        merged.update(read_checkpoint_rows(chunk_file))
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
    manifest.update({"version": "2.0.6", "start_date": history_start,
                     "target_end_date": target_end, "batch_size": BATCH_SIZE,
                     "total_stocks": len(stocks),
                     "updated_at": datetime.now(timezone.utc).isoformat()})
    (HISTORY / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    clear_batch_checkpoints(batch)
    set_output("result", "complete" if state["all_batches_complete"] else "published")
    set_output("batch", batch)
    print(f"Published shard {batch}: {len(selected)} stocks; "
          f"{state['completed_batches']}/{state['expected_batches']} shards verified.")


if __name__ == "__main__":
    main()


if __name__ == "__main__":
    main()
