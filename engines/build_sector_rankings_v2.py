#!/usr/bin/env python3
"""V2 sector strength + within-sector stock ranking; additive to V1 outputs."""
from __future__ import annotations
import argparse, gzip, json, math, os, sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Ensure repository-root helper modules are importable when this file is run as
# `python engines/build_sector_rankings_v2.py` in GitHub Actions.
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
HISTORY = ROOT / 'data' / 'history'
LATEST_V2 = ROOT / 'data' / 'v2' / 'latest_market.json'
OUT = ROOT / 'data' / 'v2' / 'sector_rankings.json'
INTEGRITY_OUT = ROOT / 'data' / 'v2' / 'history_integrity_report.json'
MIN_AVG_VALUE = 30_000_000
INDUSTRY_CODES = {'01':'水泥工業','02':'食品工業','03':'塑膠工業','04':'紡織纖維','05':'電機機械','06':'電器電纜','08':'玻璃陶瓷','09':'造紙工業','10':'鋼鐵工業','11':'橡膠工業','12':'汽車工業','14':'建材營造','15':'航運業','16':'觀光事業','17':'金融保險','18':'貿易百貨','19':'綜合','20':'其他','21':'化學工業','22':'生技醫療','23':'油電燃氣','24':'半導體業','25':'電腦及週邊','26':'光電業','27':'通信網路','28':'電子零組件','29':'電子通路','30':'資訊服務','31':'其他電子','32':'文化創意','33':'農業科技','34':'電子商務','35':'綠能環保','36':'數位雲端','37':'運動休閒','38':'居家生活','39':'其他'}

# Official TWSE industry classification is reused when the existing model has it;
# otherwise the established project's classification helper provides a fallback.
def load_industry_map():
    # Prefer the complete official issuer CSV mapping. The previous V2.0.1
    # implementation only harvested symbols from legacy TOP10 lists, which
    # caused most otherwise-classifiable stocks to appear as 未分類.
    result = {}
    source = 'unavailable'
    try:
        import build_industry_strength as old
        official = old.fetch_official_industry_map() if os.getenv('V2_FETCH_CLASSIFICATION', '1') == '1' else {}
        if official:
            result.update({str(k): str(v) for k, v in official.items() if str(k).strip() and str(v).strip()})
            source = 'official_sfb_twse_issuer_csv'
        return result, old.industry, source
    except Exception as exc:
        return result, None, f'unavailable:{type(exc).__name__}'

def load_history():
    manifest_path = HISTORY / 'manifest.json'
    if not manifest_path.exists():
        raise RuntimeError('Missing data/history/manifest.json')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    series = defaultdict(dict); names = {}
    for part in manifest.get('parts', []):
        path = HISTORY / part['file']
        if not path.exists():
            raise RuntimeError(f'Missing history shard: {path.name}')
        with gzip.open(path, 'rt', encoding='utf-8') as fh:
            for line in fh:
                try:
                    r = json.loads(line); sid = str(r.get('stock_id', '')).strip()
                    # V1 history currently contains TWSE symbols only. Ignore ETFs/non-common tickers.
                    if len(sid) != 4 or not sid.isdigit() or sid.startswith('0'):
                        continue
                    date = str(r.get('date', ''))[:10]
                    close = float(r.get('close') or 0); money = float(r.get('Trading_money') or 0)
                    if len(date) == 10 and close > 0 and money >= 0:
                        series[sid][date] = (close, money)
                        names[sid] = str(r.get('stock_name') or sid)
                except (ValueError, TypeError, json.JSONDecodeError):
                    continue
    return series, names, manifest

def clamp(x, lo=0, hi=100): return max(lo, min(hi, x))
def avg(xs): return sum(xs) / len(xs) if xs else 0.0

def rankable_industry_groups(groups):
    """Exclude the 未分類 diagnostic bucket from sector strength rankings."""
    return {name: members for name, members in groups.items() if name != "未分類"}


def sample_quality(stock_count):
    if stock_count < 5: return 'insufficient', '樣本不足'
    if stock_count < 10: return 'low_sample', '低樣本觀察'
    return 'usable', '正式觀察'

def bounded_money_growth_score(raw_growth):
    bounded = max(-200.0, min(300.0, float(raw_growth)))
    return 50 + 50 * math.tanh(bounded / 100)

def score_component(value, low, high):
    """Map a raw metric to a bounded 0..100 component."""
    if high <= low:
        return 0.0
    return clamp((float(value) - low) / (high - low) * 100.0)


def score_stock(sid, name, industry, values, date, expected_dates=None):
    # Require exact market-session coverage; never use the Nth older bar as a
    # substitute when one or more trading sessions are missing.
    vals = sorted((d, v[0], v[1]) for d, v in values.items() if d <= date)
    if len(vals) < 61 or vals[-1][0] != date:
        return None
    if expected_dates:
        required = expected_dates[-61:]
        available = {x[0] for x in vals}
        if len(required) != 61 or any(d not in available for d in required):
            return None
    by_date = {x[0]: x for x in vals}
    required = expected_dates[-61:] if expected_dates else [x[0] for x in vals[-61:]]
    if any(d not in by_date for d in required):
        return None
    window = [by_date[d] for d in required]
    closes = [x[1] for x in window]
    money = [x[2] for x in window]
    avg20 = avg(money[-20:])
    avg5 = avg(money[-5:])
    prev20 = avg(money[-40:-20])
    if avg20 < MIN_AVG_VALUE:
        return None
    close = closes[-1]
    ret5 = (close / closes[-6] - 1) * 100
    ret20 = (close / closes[-21] - 1) * 100
    ret60 = (close / closes[-61] - 1) * 100
    ma5, ma20, ma60 = avg(closes[-5:]), avg(closes[-20:]), avg(closes[-60:])
    ma20_gap = (close / ma20 - 1) * 100 if ma20 else 0.0
    vol_ratio = avg5 / avg20 if avg20 else 0.0
    money_growth = (avg5 / prev20 - 1) * 100 if prev20 > 0 else 0.0
    trend = 100 if close > ma5 > ma20 > ma60 else 75 if close > ma20 > ma60 else 50 if close > ma20 else 25 if close > ma60 else 0

    # Standardized components: fixed scales prevent score saturation caused by
    # adding raw percentage returns directly to a 0..100 base score.
    momentum5 = score_component(ret5, -10, 15)
    momentum20 = score_component(ret20, -15, 30)
    liquidity_momentum = score_component(money_growth, -50, 100)
    volume_quality = score_component(vol_ratio, 0.5, 2.0)
    stability = 100 - score_component(abs(ma20_gap), 5, 25)
    short_raw = (momentum5 * .20 + momentum20 * .15 + liquidity_momentum * .15 +
                 trend * .20 + volume_quality * .10 + stability * .10 +
                 score_component(ret5 - ret20 / 4, -5, 10) * .10)
    swing_raw = (momentum20 * .25 + score_component(ret60, -20, 40) * .20 +
                 trend * .25 + liquidity_momentum * .10 +
                 volume_quality * .05 + stability * .15)

    # Explicit chase-risk deduction. Strong momentum remains visible but is
    # penalized when the move is extended over five sessions or above MA20.
    heat_penalty = max(0, ret5 - 12) * 1.2 + max(0, ma20_gap - 12) * 1.0
    heat_penalty = min(35, heat_penalty)
    short_score = clamp(short_raw - heat_penalty)
    swing_penalty = min(25, max(0, ma20_gap - 20) * .5)
    swing_score = clamp(swing_raw - swing_penalty)

    return {'stock_id': sid, 'stock_name': name, 'industry': industry, 'close': round(close, 2),
            'ret5': round(ret5, 2), 'ret20': round(ret20, 2), 'ret60': round(ret60, 2),
            'ma5': round(ma5, 2), 'ma20': round(ma20, 2), 'ma60': round(ma60, 2),
            'ma20_gap_pct': round(ma20_gap, 2),
            'avg20_trading_value': round(avg20), 'volume_value_ratio': round(vol_ratio, 2),
            'money_growth': round(money_growth, 2), 'trend_score': round(trend, 1),
            'heat_penalty': round(heat_penalty, 1), 'swing_heat_penalty': round(swing_penalty, 1),
            'short_score': round(short_score, 1), 'swing_score': round(swing_score, 1)}


def validate_history_integrity(series, manifest, target_date, min_bars=61,
                              snapshot_stock_ids=None, minimum_snapshot_rows=300):
    """Validate retained history; allow a verified official snapshot to bridge only the final session.

    Older missing bars are never estimated. Symbols with gaps in the required
    market sessions are excluded individually by score_stock().
    """
    manifest_end = str(manifest.get('end_date') or '')
    archived_dates = sorted({d for rows in series.values() for d in rows if d < target_date})
    latest_archived_date = archived_dates[-1] if archived_dates else ''
    snapshot_ids = set(snapshot_stock_ids or [])
    snapshot_count = len(snapshot_ids)
    watermark_matches = bool(
        manifest_end == target_date or
        (manifest_end and latest_archived_date and manifest_end == latest_archived_date)
    )
    snapshot_bridge = bool(manifest_end < target_date and latest_archived_date
                           and manifest_end == latest_archived_date
                           and manifest.get('all_batches_complete') is True
                           and snapshot_count >= minimum_snapshot_rows)
    result = {
        'status': 'PASS', 'target_date': target_date, 'manifest_end_date': manifest_end,
        'latest_archived_date': latest_archived_date, 'market_session_count': 0,
        'checked_symbols': len(series), 'stale_archive': False,
        'snapshot_bridge': snapshot_bridge, 'snapshot_date': target_date if snapshot_bridge else None,
        'snapshot_stock_count': snapshot_count, 'symbols_missing_sessions': 0,
        'examples': [], 'calendar_basis': 'union_of_observed_market_daily_bars_plus_verified_official_snapshot'
    }
    if manifest_end < target_date and not snapshot_bridge:
        result['status'] = 'BLOCKED_STALE_ARCHIVE'
        result['stale_archive'] = True
    elif manifest_end > target_date or not watermark_matches:
        result['status'] = 'BLOCKED_ARCHIVE_WATERMARK_MISMATCH'
        result['stale_archive'] = True

    market_dates = sorted({d for rows in series.values() for d in rows if d <= target_date})
    if snapshot_bridge and target_date not in market_dates:
        market_dates.append(target_date)
        market_dates.sort()
    result['market_session_count'] = len(market_dates)
    required = market_dates[-min_bars:]
    if len(required) < min_bars:
        result['status'] = 'BLOCKED_INSUFFICIENT_MARKET_CALENDAR'
    for sid, rows in series.items():
        missing = [d for d in required if d not in rows]
        if missing:
            result['symbols_missing_sessions'] += 1
            if len(result['examples']) < 20:
                result['examples'].append({'stock_id': sid, 'missing_dates': missing[-10:]})
    result['symbols_excluded_due_to_gaps'] = result['symbols_missing_sessions']
    result['symbol_gap_policy'] = 'exclude_incomplete_symbols_individually'
    result['required_sessions'] = required
    # Keep the legacy PASS contract for a usable market calendar. Per-symbol
    # exclusions are reported separately and enforced by score_stock().
    result['status_detail'] = (
        'PASS_WITH_SYMBOL_EXCLUSIONS'
        if result['status'] == 'PASS' and result['symbols_missing_sessions']
        else result['status']
    )
    return result

def build(date=None):
    series, names, manifest = load_history()
    v2 = json.loads(LATEST_V2.read_text(encoding='utf-8')) if LATEST_V2.exists() else {}
    legacy_latest_path = ROOT / 'data' / 'latest.json'
    legacy_latest = json.loads(legacy_latest_path.read_text(encoding='utf-8')) if legacy_latest_path.exists() else {}
    date = date or v2.get('trade_date') or legacy_latest.get('trade_date') or max((max(x) for x in series.values() if x), default=None)
    # Only valid ordinary-stock rows from the exact official snapshot date may bridge the final session.
    snapshot_stock_ids = set()
    for r in legacy_latest.get('rows', []):
        sid = str(r.get('stock_id', '')).strip()
        if len(sid) == 4 and sid.isdigit() and not sid.startswith('0') and str(r.get('date', ''))[:10] == date:
            try:
                close = float(r.get('close') or 0); money = float(r.get('Trading_money') or r.get('money') or 0)
                if close > 0:
                    series[sid][date] = (close, money)
                    names[sid] = str(r.get('stock_name') or sid)
                    snapshot_stock_ids.add(sid)
            except (ValueError, TypeError):
                pass
    if not date: raise RuntimeError('No usable trading date')
    integrity = validate_history_integrity(series, manifest, date, 61, snapshot_stock_ids)
    scoring_integrity_ok = integrity['status'] == 'PASS'
    industry_map, industry_fn, classification_source = load_industry_map()
    stocks = []
    for sid, values in series.items():
        name = names.get(sid, sid)
        ind = industry_map.get(sid)
        if not ind and industry_fn:
            try: ind = industry_fn(sid, name, industry_map)
            except Exception: ind = None
        ind = INDUSTRY_CODES.get(str(ind).zfill(2), ind) if str(ind).isdigit() else ind
        ind = ind or '未分類'
        item = score_stock(sid, name, ind, values, date, integrity.get('required_sessions')) if scoring_integrity_ok else None
        if item: stocks.append(item)
    if not stocks and scoring_integrity_ok:
        raise RuntimeError('No stocks passed 61-session completeness and 20-day liquidity checks')
    groups = defaultdict(list)
    for s in stocks:
        groups[s['industry']].append(s)
    # 未分類 is a data-quality bucket, not a real industry; never rank it as a sector.
    ranked_groups = {name: members for name, members in groups.items() if name != '未分類'}
    market_ret5 = avg([s['ret5'] for s in stocks]); market_ret20 = avg([s['ret20'] for s in stocks])
    sectors = []
    for name, members in ranked_groups.items():
        breadth = sum(x['ret5'] > 0 for x in members) / len(members) * 100
        relative = avg([x['ret20'] for x in members]) - market_ret20
        money_growth = avg([x['money_growth'] for x in members])
        trend = avg([x['trend_score'] for x in members])
        short_avg = avg([x['short_score'] for x in members]); swing_avg = avg([x['swing_score'] for x in members])
        relative_score = 50 + 50 * math.tanh(relative / 10)
        money_score = 50 + 50 * math.tanh(money_growth / 100)
        # A bounded money-growth contribution prevents extreme one-week spikes
        # from dominating the sector score. Raw growth remains visible separately.
        money_score = bounded_money_growth_score(money_growth)
        strength = clamp(breadth * .25 + relative_score * .20 + money_score * .15 + trend * .20 + short_avg * .10 + swing_avg * .10)
        quality, sample_status = sample_quality(len(members))
        sectors.append({'industry': name, 'stock_count': len(members), 'sample_quality': quality, 'up_breadth_pct': round(breadth, 1),
                        'relative_strength_20d': round(relative, 2), 'avg_money_growth_pct': round(money_growth, 2),
                        'trend_pct': round(trend, 1), 'avg_short_score': round(short_avg, 1),
                        'avg_swing_score': round(swing_avg, 1), 'strength': round(strength, 1),
                        'status': sample_status if quality != 'usable' else '強勢' if strength >= 75 else '偏強' if strength >= 60 else '中性' if strength >= 45 else '偏弱'})
    sectors.sort(key=lambda x: (-x['strength'], -x['stock_count']))
    sector_members = {}
    for sec in sectors:
        members = sorted(ranked_groups[sec['industry']], key=lambda x: (-x['short_score'], x['heat_penalty'], -x['avg20_trading_value'], x['stock_id']))
        swing = sorted(ranked_groups[sec['industry']], key=lambda x: (-x['swing_score'], x['swing_heat_penalty'], -x['avg20_trading_value'], x['stock_id']))
        sector_members[sec['industry']] = {'short': members[:10], 'swing': swing[:10]}
    # Preserve unclassified stocks for diagnostics, separately from ranked industries.
    if '未分類' in groups:
        members = groups['未分類']
        sector_members['未分類'] = {
            'short': sorted(members, key=lambda x: (-x['short_score'], x['heat_penalty'], -x['avg20_trading_value'], x['stock_id']))[:10],
            'swing': sorted(members, key=lambda x: (-x['swing_score'], x['swing_heat_penalty'], -x['avg20_trading_value'], x['stock_id']))[:10]
        }
    v2_rows = v2.get('rows', [])
    tpex_rows = [r for r in v2_rows if r.get('market') == 'tpex']
    payload = {'schema_version': '2.0.5', 'status': 'ready_with_market_coverage_limit' if scoring_integrity_ok else integrity['status'], 'trade_date': date,
        'generated_at': datetime.now(timezone.utc).isoformat(), 'universe': 'TWSE history-scored candidate stocks with >=61 daily bars and >=NT$30M 20-session average trading value; TPEx pending history integration',
        'filters': {'minimum_history_bars': 61, 'minimum_20d_average_trading_value_twd': MIN_AVG_VALUE, 'strict_session_completeness': True, 'official_snapshot_bridge': True},
        'history_integrity': integrity,
        'coverage': {'twse_scored_stocks': len(stocks), 'tpex_current_snapshot_rows': len(tpex_rows), 'tpex_historical_scoring': 'pending', 'industries_with_fewer_than_5_stocks': sum(1 for x in sectors if x['stock_count'] < 5),
                     'industries_with_5_to_9_stocks': sum(1 for x in sectors if 5 <= x['stock_count'] < 10),
                     'unclassified_stock_count': sum(1 for x in stocks if x['industry'] == '未分類'),
                     'classified_stock_count': sum(1 for x in stocks if x['industry'] != '未分類'),
                     'classification_coverage_pct': round(sum(1 for x in stocks if x['industry'] != '未分類') / max(1, len(stocks)) * 100, 1),
                     'official_classified_stock_count': sum(1 for x in stocks if x['stock_id'] in industry_map),
                     'official_classification_coverage_pct': round(sum(1 for x in stocks if x['stock_id'] in industry_map) / max(1, len(stocks)) * 100, 1),
                     'classification_source': classification_source,
                     'classification_status': 'PASS' if sum(1 for x in stocks if x['industry'] != '未分類') / max(1, len(stocks)) >= 0.90 else 'BLOCKED_LOW_COVERAGE',
                     'note': 'Classification coverage includes official mapping and documented keyword fallback; official-only coverage is reported separately. TPEx current-day rows are available in Phase 1 snapshot, but historical TPEx bars are not yet present in the retained history shards; TPEx is not mixed into the scored ranking.'},
        'market_baseline': {'avg_ret5_pct': round(market_ret5, 2), 'avg_ret20_pct': round(market_ret20, 2)},
        'industry_formula_pct': {'up_breadth': 25, 'relative_strength_20d': 20, 'money_growth': 15, 'moving_average_trend': 20, 'average_short_score': 10, 'average_swing_score': 10},
        'sector_ranking': sectors, 'stocks_by_industry': sector_members,
        'notes': ['V2.0.8 verified official snapshot may bridge only the final session; incomplete symbols are excluded individually and older history gaps are never estimated.', 'V2.0.5 strict archive watermark + per-symbol session gate and standardized scores: plan, research, test-first, implement, review, verify, record.', '產業少於5檔標記樣本不足；5至9檔標記低樣本觀察；10檔以上才列正式產業排名。', '未分類股票僅供診斷，不納入產業強度排名。分類覆蓋率低於90%時標記 BLOCKED_LOW_COVERAGE。', '產業排名與個股排名為獨立 V2 模組，不覆寫 V1.9.9 ranking.json。', '個股分數為產業內比較用的 V2 相對分數，不等同 V1.9.9 原始分數。', 'TPEx 歷史日K尚未完成官方端點與欄位驗證，因此上櫃資料不納入歷史評分；不得以當日快照替代歷史資料。', '分類覆蓋率以本次實際評分股票為分母；官方分類來源與未分類數量均明確輸出。', '成交金額成長率保留原始值供診斷，產業強度分數採有界值避免極端值主導。', '短線與波段分數採固定區間正規化，短線加入追高扣分；歷史資料未通過完整性閘門時不發布個股排名。']}
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    INTEGRITY_OUT.write_text(json.dumps(integrity, ensure_ascii=False, indent=2), encoding='utf-8')
    return payload

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--date'); a = p.parse_args()
    d = build(a.date); print(json.dumps({'status': d['status'], 'trade_date': d['trade_date'], 'twse_scored_stocks': d['coverage']['twse_scored_stocks'], 'industries': len(d['sector_ranking']), 'tpex_historical_scoring': d['coverage']['tpex_historical_scoring'], 'history_integrity': d['history_integrity']['status'], 'scored': d['coverage']['twse_scored_stocks']}, ensure_ascii=False, indent=2))
