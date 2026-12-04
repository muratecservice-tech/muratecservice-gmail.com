#!/usr/bin/env python3
"""Publish a validated TWSE listed-stock close snapshot using two official TWSE interfaces."""
import json, re, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

PRIMARY_URL = "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL"
SECONDARY_URL = "https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX"
OUT = Path("data/latest.json")
TAIPEI = ZoneInfo("Asia/Taipei")
HEADERS = {"User-Agent": "Mozilla/5.0 TaiwanStockAI/1.9.10", "Accept": "application/json"}

def num(v):
    s = str(v or "").replace(",", "").strip()
    if not s or s in {"--", "X", "-", "不適用", "除息", "除權"}: return None
    s = s.replace("+", "")
    try: return float(s)
    except (ValueError, TypeError): return None

def roc_date(v):
    s = re.sub(r"\D", "", str(v or ""))
    if len(s) == 7: return f"{int(s[:3])+1911:04d}-{s[3:5]}-{s[5:7]}"
    if len(s) == 8 and s.startswith(("19", "20")): return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    m = re.fullmatch(r"(\d{2,3})/(\d{1,2})/(\d{1,2})", str(v or "").strip())
    if m: return f"{int(m.group(1))+1911:04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    raise ValueError(f"Invalid TWSE date: {v}")

def get_json(url, timeout=35):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8-sig"))

def keep_stock(sid, name):
    return bool(re.fullmatch(r"\d{4,6}", sid)) and not sid.startswith("00") and not re.search(r"ETF|指數|權證|債券|受益證券", name, re.I)

def make_row(sid, name, d, o, h, l, c, volume, money):
    vals = [num(x) for x in (o,h,l,c)]
    if not sid or not name or not all(v is not None and v > 0 for v in vals): return None
    return {"stock_id":sid, "stock_name":name, "date":d, "open":vals[0], "max":vals[1],
            "min":vals[2], "close":vals[3], "Trading_Volume":num(volume), "Trading_money":num(money)}

def fetch_primary():
    payload = get_json(PRIMARY_URL)
    if not isinstance(payload, list) or not payload: raise RuntimeError("TWSE OpenAPI returned no rows")
    rows=[]; dates=set(); univ=[]
    for x in payload:
        sid=str(x.get("Code", "")).strip(); name=str(x.get("Name", "")).strip()
        if not keep_stock(sid,name): continue
        d=roc_date(x.get("Date")); dates.add(d)
        row=make_row(sid,name,d,x.get("OpeningPrice"),x.get("HighestPrice"),x.get("LowestPrice"),x.get("ClosingPrice"),x.get("TradeVolume"),x.get("TradeValue"))
        if row: rows.append(row); univ.append({"stock_id":sid,"stock_name":name,"market_type":"twse","updated_at":datetime.now(timezone.utc).isoformat()})
    if len(dates)!=1 or len(rows)<500: raise RuntimeError(f"Primary snapshot invalid: dates={sorted(dates)}, valid_rows={len(rows)}")
    return next(iter(dates)), rows, univ

def fetch_secondary():
    """Use date-addressable TWSE after-market MI_INDEX as an independent date/data check."""
    today=datetime.now(TAIPEI).date()
    last_error="no matching trading-day data"
    for offset in range(0, 15):
        target=today-timedelta(days=offset)
        ymd=target.strftime("%Y%m%d")
        url=f"{SECONDARY_URL}?date={ymd}&type=ALLBUT0999&response=json"
        try:
            payload=get_json(url)
            if payload.get("stat") != "OK":
                last_error=str(payload.get("stat") or "TWSE MI_INDEX unavailable")
                continue
            tables=payload.get("tables") or []
            table=None
            for t in tables:
                fields=[str(x).strip() for x in (t.get("fields") or [])]
                if "證券代號" in fields and "收盤價" in fields and "開盤價" in fields:
                    table=(fields,t.get("data") or [])
                    break
            if not table: 
                last_error="MI_INDEX response has no all-stock OHLC table"
                continue
            fields,data=table; ix={k:i for i,k in enumerate(fields)}
            required=["證券代號","證券名稱","開盤價","最高價","最低價","收盤價"]
            if any(k not in ix for k in required):
                last_error="MI_INDEX fields incomplete"
                continue
            rows=[]
            for item in data:
                if len(item)<=max(ix.values()): continue
                sid=str(item[ix["證券代號"]]).strip(); name=str(item[ix["證券名稱"]]).strip()
                if not keep_stock(sid,name): continue
                row=make_row(sid,name,target.isoformat(),item[ix["開盤價"]],item[ix["最高價"]],
                             item[ix["最低價"]],item[ix["收盤價"]],
                             item[ix["成交股數"]] if "成交股數" in ix else None,
                             item[ix["成交金額"]] if "成交金額" in ix else None)
                if row: rows.append(row)
            if len(rows)>=500:
                rows.sort(key=lambda r:r["stock_id"])
                return target.isoformat(), rows
            last_error=f"MI_INDEX returned only {len(rows)} valid stock rows for {ymd}"
        except Exception as e:
            last_error=f"{ymd}: {e}"
    raise RuntimeError(f"Secondary TWSE MI_INDEX validation failed: {last_error}")

def validate_pair(primary, secondary):
    pd, prows, univ = primary
    sd, srows = secondary
    if pd != sd:
        raise RuntimeError(f"TWSE sources disagree on trade date: OpenAPI={pd}, MI_INDEX={sd}")
    pmap={r["stock_id"]:r for r in prows}; smap={r["stock_id"]:r for r in srows}
    common=set(pmap)&set(smap)
    if len(common)<500:
        raise RuntimeError(f"TWSE sources overlap too little: {len(common)} stocks")
    matches=0
    for sid in common:
        a,b=pmap[sid],smap[sid]
        if all(abs(a[k]-b[k]) <= max(0.011, abs(a[k])*0.0001) for k in ("open","max","min","close")):
            matches+=1
    ratio=matches/len(common)
    if ratio<0.98:
        raise RuntimeError(f"TWSE OHLC cross-check failed: {matches}/{len(common)} matched ({ratio:.1%})")
    return {
        "version":"1.9.10",
        "source":"TWSE OpenAPI STOCK_DAY_ALL + TWSE RWD MI_INDEX (dual-source verified)",
        "trade_date":pd,
        "updated_at":datetime.now(timezone.utc).isoformat(),
        "count":len(prows),
        "validation":{"primary":"TWSE OpenAPI STOCK_DAY_ALL","secondary":"TWSE RWD MI_INDEX",
                      "secondary_trade_date":sd,"overlap_stocks":len(common),
                      "ohlc_match_rate":round(ratio,5),"verified":True},
        "universe":univ,
        "rows":prows
    }

if __name__ == "__main__":
    last=None
    for attempt in range(6):
        try:
            primary=fetch_primary()
            secondary=fetch_secondary()
            data=validate_pair(primary,secondary)
            if OUT.exists():
                previous=json.loads(OUT.read_text(encoding="utf-8"))
                previous_day=str(previous.get("trade_date") or "")
                if previous_day and data["trade_date"] < previous_day:
                    raise RuntimeError(f"Refusing date downgrade: new={data['trade_date']} published={previous_day}")
            OUT.parent.mkdir(parents=True,exist_ok=True)
            OUT.write_text(json.dumps(data,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
            status={k:data[k] for k in ("version","source","trade_date","updated_at","count","validation")}
            Path("data/status.json").write_text(json.dumps(status,ensure_ascii=False,indent=2),encoding="utf-8")
            print(f"Published {data['count']} TWSE stocks for {data['trade_date']}; dual-source OHLC match={data['validation']['ohlc_match_rate']:.1%}")
            break
        except Exception as e:
            last=e
            print(f"::warning::Attempt {attempt+1}/6 failed: {e}")
            if attempt<5: time.sleep(300)
    else:
        raise SystemExit(f"TWSE dual-source update failed; previous published snapshot retained: {last}")
