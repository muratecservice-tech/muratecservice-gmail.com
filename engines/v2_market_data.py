#!/usr/bin/env python3
"""Selection Engine 2.0 Phase 1: TWSE + TPEx daily market data and universe validation.

This module is deliberately additive: it does not modify V1.9.9 files or outputs.
"""
from __future__ import annotations
import argparse, json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "v2"
SOURCES = {
    "twse": "https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL",
    "tpex": "https://www.tpex.org.tw/openapi/v1/tpex_mainboard_daily_close_quotes",
}
HEADERS = {"User-Agent": "Mozilla/5.0 TaiwanStockAI-SelectionEngine/2.0", "Accept": "application/json"}
# Name-based exclusions are a defensive first pass only. A production-grade
# instrument master remains the authoritative source for security type.
EXCLUDED_NAME = re.compile(
    r"ETF|ETN|指數|權證|債券|受益證券|存託憑證|特別股|認購|認售|\bREIT\b|\bREITS\b|\bTDR\b|\bDR\b|\bN\b$|\bBOND\b|\bWARRANT\b|\bCALL\b|\bPUT\b|\b牛證|\b熊證|\b認股權|\b公司債|\b可轉債|\b金融債|\b國債|\b公債|\b美債|\b投資級債|\b高收益債|\b收益平準金|\b高股息|\b市值型|\b科技型|\bESG|\b多因子",
    re.I,
)
ALIASES = {
    "id": ["Code", "SecuritiesCompanyCode", "證券代號", "代號", "股票代號", "股票代碼", "公司代號"],
    "name": ["Name", "CompanyName", "證券名稱", "名稱", "股票名稱", "公司名稱"],
    "date": ["Date", "資料日期", "日期", "交易日期"],
    "open": ["OpeningPrice", "Open", "開盤", "開盤價", "開盤價格"],
    "high": ["HighestPrice", "High", "最高", "最高價", "最高價格"],
    "low": ["LowestPrice", "Low", "最低", "最低價", "最低價格"],
    "close": ["ClosingPrice", "Close", "收盤", "收盤價", "收盤價格"],
    "volume": ["TradeVolume", "TradingShares", "成交股數", "成交量", "成交數量"],
    "value": ["TradeValue", "TransactionAmount", "成交金額", "成交值"],
    "transactions": ["Transaction", "TransactionNumber", "Transactions", "成交筆數", "成交次數"],
}

def first(row: dict, keys: list[str], default=None):
    for key in keys:
        if key in row and row[key] not in (None, "", "--", "-"):
            return row[key]
    return default

def number(value):
    if value is None: return None
    s = str(value).strip().replace(",", "").replace("元", "")
    if s in ("", "--", "-", "X", "不適用"): return None
    try: return float(s)
    except (TypeError, ValueError): return None

def normalize_date(value):
    if value is None: return None
    s = str(value).strip()
    digits = re.sub(r"\D", "", s)
    if len(digits) == 7:
        return f"{int(digits[:3])+1911:04d}-{digits[3:5]}-{digits[5:7]}"
    if len(digits) == 8 and digits[:2] in ("19", "20"):
        return f"{digits[:4]}-{digits[4:6]}-{digits[6:8]}"
    m = re.fullmatch(r"(\d{2,3})/(\d{1,2})/(\d{1,2})", s)
    if m: return f"{int(m.group(1))+1911:04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return s[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", s) else None

def is_common_stock(stock_id: str, name: str) -> bool:
    # Ordinary TWSE/TPEx listed common stocks use 4-digit codes in the
    # current official snapshots. 5/6-digit instruments are held out until
    # an official security-master confirms their type.
    return bool(re.fullmatch(r"\d{4}", stock_id)) and not stock_id.startswith("0") and not EXCLUDED_NAME.search(name)

def normalize_row(raw: dict, market: str, fallback_date=None):
    sid = str(first(raw, ALIASES["id"], "")).strip()
    name = str(first(raw, ALIASES["name"], "")).strip()
    if not is_common_stock(sid, name): return None
    d = normalize_date(first(raw, ALIASES["date"], fallback_date))
    vals = {k: number(first(raw, ALIASES[k])) for k in ("open", "high", "low", "close")}
    if not d or any(v is None or v <= 0 for v in vals.values()): return None
    if vals["high"] < max(vals["open"], vals["close"]) or vals["low"] > min(vals["open"], vals["close"]) or vals["high"] < vals["low"]:
        return None
    return {
        "stock_id": sid, "stock_name": name, "market": market,
        "date": d, **vals,
        "volume_shares": number(first(raw, ALIASES["volume"])),
        "trading_value": number(first(raw, ALIASES["value"])),
        "transactions": number(first(raw, ALIASES["transactions"])),
        "source": "TWSE OpenAPI" if market == "twse" else "TPEx OpenAPI",
    }

def fetch_json(url: str, timeout=25):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=timeout) as response:
        if response.status != 200: raise RuntimeError(f"HTTP {response.status}: {url}")
        payload = json.loads(response.read().decode("utf-8-sig"))
    if not isinstance(payload, list):
        raise RuntimeError(f"Expected JSON array from {url}; received {type(payload).__name__}")
    return payload

def normalize_market(raw_rows, market, min_rows):
    rows=[]; rejected=0
    for raw in raw_rows:
        if not isinstance(raw, dict): rejected += 1; continue
        row=normalize_row(raw, market)
        if row is None: rejected += 1
        else: rows.append(row)
    ids=[r["stock_id"] for r in rows]
    if len(ids) != len(set(ids)):
        dup=sorted({x for x in ids if ids.count(x)>1})
        raise RuntimeError(f"{market}: duplicate stock IDs: {dup[:10]}")
    dates=sorted({r["date"] for r in rows})
    if len(dates) != 1:
        raise RuntimeError(f"{market}: expected one trade date, got {dates[:5]}")
    if len(rows) < min_rows:
        raise RuntimeError(f"{market}: only {len(rows)} valid common-stock rows; minimum={min_rows}")
    return rows, {"raw_rows":len(raw_rows),"valid_rows":len(rows),"rejected_rows":rejected,"trade_date":dates[0],"duplicate_ids":0}

def validate_combined(rows_by_market):
    twse=rows_by_market["twse"]; tpex=rows_by_market["tpex"]
    dates={m: sorted({r["date"] for r in rows})[0] for m,rows in rows_by_market.items()}
    if dates["twse"] != dates["tpex"]:
        raise RuntimeError(f"Market date mismatch: TWSE={dates['twse']} TPEx={dates['tpex']}; refusing mixed-date universe")
    ids=[r["stock_id"] for rs in rows_by_market.values() for r in rs]
    if len(ids) != len(set(ids)):
        duplicates=sorted({x for x in ids if ids.count(x)>1})
        raise RuntimeError(f"Cross-market duplicate stock IDs: {duplicates[:20]}")
    return dates["twse"]

def build_universe(rows, min_avg_value=30_000_000):
    """Phase-1 tradable universe from current official snapshots.
    The 20-session average filter is deferred until historical daily bars are joined.
    Current-day value is recorded but never substituted for the 20-day average.
    """
    result=[]
    for r in rows:
        value=r.get("trading_value")
        result.append({
            "stock_id":r["stock_id"], "stock_name":r["stock_name"], "market":r["market"],
            "instrument_type":"common_stock_candidate", "trade_date":r["date"],
            "latest_trading_value":value,
            "classification_status":"candidate_only_name_and_code_screen",
            "liquidity_filter":"pending_20d_average",
            "required_avg_20d_trading_value":min_avg_value,
            "eligible_for_scoring":False,
            "eligibility_note":"Awaiting validated 20-session history; latest-day value is not a substitute.",
        })
    return sorted(result,key=lambda x:(x["market"],x["stock_id"]))

def run(args):
    if args.fixture:
        fixture=ROOT/"tests"/"fixtures"/"market_sample.json"
        payload=json.loads(fixture.read_text(encoding="utf-8"))
        raw_by={k:payload[k] for k in ("twse","tpex")}
    else:
        raw_by={m:fetch_json(url) for m,url in SOURCES.items()}
    rows_by={}; checks={}
    for market in ("twse","tpex"):
        rows_by[market],checks[market]=normalize_market(raw_by[market],market,args.min_rows)
    trade_date=validate_combined(rows_by)
    rows=rows_by["twse"]+rows_by["tpex"]
    universe=build_universe(rows,args.min_avg_value)
    now=datetime.now(timezone.utc).isoformat()
    OUT.mkdir(parents=True,exist_ok=True)
    snapshot={"schema_version":"2.0.0-phase1","trade_date":trade_date,"generated_at":now,"markets":checks,"count":len(rows),"rows":sorted(rows,key=lambda r:(r["market"],r["stock_id"]))}
    universe_payload={"schema_version":"2.0.0-phase1","trade_date":trade_date,"generated_at":now,"count":len(universe),"market_counts":{m:sum(1 for x in universe if x["market"]==m) for m in ("twse","tpex")},"liquidity_rule":{"metric":"20-session average trading value","minimum_twd":args.min_avg_value,"status":"pending_history_join"},"instruments":universe}
    report={"status":"ready_for_phase1_review_with_candidate_universe_only","trade_date":trade_date,"generated_at":now,"checks":{"both_markets_present":True,"same_trade_date":True,"unique_market_stock_keys":True,"ohlc_validated":True,"minimum_rows_per_market":args.min_rows,"20d_liquidity_filter":"NOT_RUN - requires historical daily value series"},"markets":checks,"total_rows":len(rows),"scoring_enabled":False,"instrument_classification":"candidate_screen_only_not_official_security_master"}
    for name,obj in (("latest_market.json",snapshot),("universe.json",universe_payload),("validation_report.json",report)):
        (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--min-rows",type=int,default=300,help="Minimum valid ordinary-stock rows per market")
    p.add_argument("--min-avg-value",type=int,default=30_000_000)
    p.add_argument("--fixture",action="store_true",help="Run deterministic local fixture; no network")
    args=p.parse_args()
    run(args)
if __name__=="__main__": main()
