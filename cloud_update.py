#!/usr/bin/env python3
"""Build a daily TWSE-only snapshot for the V1.6.6 PWA. No API token required."""
import json, re, time
from datetime import datetime, timezone, date
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError

URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
OUT = Path("data/latest.json")

def num(v):
    s = str(v or "").replace(",", "").strip()
    if not s or s in {"--", "X", "-"}: return None
    try: return float(s)
    except ValueError: return None

def roc_date(v):
    s = re.sub(r"\D", "", str(v or ""))
    if len(s) != 7: raise ValueError(f"Invalid ROC date: {v}")
    return f"{int(s[:3])+1911:04d}-{s[3:5]}-{s[5:7]}"

def fetch():
    req = Request(URL, headers={"User-Agent":"Mozilla/5.0 TaiwanStockAI/1.6.6"})
    with urlopen(req, timeout=40) as r: payload = json.loads(r.read().decode("utf-8-sig"))
    if not isinstance(payload, list) or not payload: raise RuntimeError("TWSE API returned no rows")
    rows=[]; univ=[]; dates=set()
    for x in payload:
        sid=str(x.get("Code", "")).strip(); name=str(x.get("Name", "")).strip()
        if not re.fullmatch(r"\d{4,6}", sid): continue
        if sid.startswith("00"): continue  # ETF / index funds
        if re.search(r"ETF|指數|權證|債券|受益證券", name, re.I): continue
        d=roc_date(x.get("Date")); dates.add(d)
        o,h,l,c=(num(x.get(k)) for k in ("OpeningPrice","HighestPrice","LowestPrice","ClosingPrice"))
        if not all(v is not None and v>0 for v in (o,h,l,c)): continue
        rows.append({"stock_id":sid,"stock_name":name,"date":d,"open":o,"max":h,"min":l,"close":c,"Trading_Volume":num(x.get("TradeVolume")),"Trading_money":num(x.get("TradeValue"))})
        univ.append({"stock_id":sid,"stock_name":name,"market_type":"twse","updated_at":datetime.now(timezone.utc).isoformat()})
    if len(dates)!=1 or not rows: raise RuntimeError(f"Unexpected snapshot dates={dates}, rows={len(rows)}")
    trade_date=next(iter(dates))
    # Validate the official date as a real calendar date before publishing.
    date.fromisoformat(trade_date)
    if trade_date > datetime.now().astimezone().date().isoformat():
        raise RuntimeError(f"TWSE returned a future trading date: {trade_date}")
    rows.sort(key=lambda r:r["stock_id"]); univ.sort(key=lambda r:r["stock_id"])
    return {"version":"1.6.6","source":"TWSE OpenAPI STOCK_DAY_ALL","trade_date":trade_date,"updated_at":datetime.now(timezone.utc).isoformat(),"count":len(rows),"universe":univ,"rows":rows}

if __name__ == "__main__":
    last=None
    for attempt in range(6):
        try:
            data=fetch()
            # Never replace a newer published trading day with an older cached/API response.
            if OUT.exists():
                try:
                    previous=json.loads(OUT.read_text(encoding="utf-8"))
                    previous_day=str(previous.get("trade_date") or "")
                    if previous_day and data["trade_date"] < previous_day:
                        raise RuntimeError(f"TWSE returned older snapshot {data['trade_date']} than published {previous_day}; refusing downgrade")
                except json.JSONDecodeError:
                    print("::warning::Existing latest.json is unreadable; replacing it with validated TWSE data")
            OUT.parent.mkdir(parents=True,exist_ok=True)
            OUT.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
            Path("data/status.json").write_text(json.dumps({k:data[k] for k in ("version","source","trade_date","updated_at","count")},ensure_ascii=False,indent=2),encoding="utf-8")
            print(f"Published {data['count']} TWSE stocks for {data['trade_date']}")
            break
        except Exception as e:
            last=e; print(f"Attempt {attempt+1}/6 failed: {e}")
            if attempt<5: time.sleep(300)
    else: raise SystemExit(f"TWSE update failed: {last}")
