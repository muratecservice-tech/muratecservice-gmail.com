'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const DATA_URL = './data/market_monitor.json';
  const STORE = 'twstock_market_monitor_v1';
  let pack = null, stockTab = 'fundamental';
  const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = (v, digits=2) => Number.isFinite(Number(v)) ? Number(v).toLocaleString('zh-TW',{minimumFractionDigits:digits,maximumFractionDigits:digits}) : '—';
  const readLocal = () => { try { return JSON.parse(localStorage.getItem(STORE) || '{"stocks":[],"etfs":[]}'); } catch { return {stocks:[],etfs:[]}; } };
  const writeLocal = x => localStorage.setItem(STORE, JSON.stringify(x));
  const empty = s => '<div class="empty">'+esc(s)+'</div>';
  const sourceLine = x => x ? '來源：'+esc(x.source||'未標示')+'｜資料日：'+esc(x.trade_date||'—')+'｜更新：'+esc(x.updated_at||'—') : '尚無資料';
  function metric(label,value,sub='') { return '<article class="monitor-stat"><small>'+esc(label)+'</small><strong>'+esc(value)+'</strong><span>'+esc(sub)+'</span></article>'; }
  function renderIndex() {
    const id=$('monitorIndexSelect')?.value || 'taiex', x=pack?.indices?.[id];
    $('monitorIndexMeta').textContent=x?sourceLine(x):'尚未取得此指數資料';
    $('monitorIndexCards').innerHTML=x?[
      metric('最新點位',fmt(x.close,2),x.session||'收盤／最近可得'),
      metric('漲跌點數',fmt(x.change,2),x.change_pct==null?'—':fmt(x.change_pct)+'%'),
      metric('資料狀態',x.status==='ready'?'已驗證':'資料待確認',x.session_label||''),
      metric('更新時間',x.updated_at||'—',x.source||'')
    ].join(''):empty('尚未發布此指數資料；不以其他指數或舊值代填。');
    $('monitorIndexChart').textContent=x?.note||'指數歷史走勢待資料管線提供。';
  }
  function renderChips() {
    const x=pack?.chips||{}, f=x.institutional||{}, m=x.margin||{};
    $('monitorChipDate').textContent='資料日期：'+(x.trade_date||'—');
    $('monitorChipCards').innerHTML=[
      metric('外資買賣超',f.foreign_net==null?'—':fmt(f.foreign_net,0)+' 億元',f.trade_date||''),
      metric('投信買賣超',f.trust_net==null?'—':fmt(f.trust_net,0)+' 億元',f.trade_date||''),
      metric('自營商買賣超',f.dealer_net==null?'—':fmt(f.dealer_net,0)+' 億元',f.trade_date||''),
      metric('融資餘額',m.margin_balance==null?'—':fmt(m.margin_balance,0)+' 億元',m.trade_date||''),
      metric('融券餘額',m.short_balance==null?'—':fmt(m.short_balance,0)+' 張',m.trade_date||''),
      metric('市場融資維持率',m.maintenance_ratio==null?'尚未提供':fmt(m.maintenance_ratio,1)+'%',m.ratio_method||'需有可驗證計算方式')
    ].join('');
    $('monitorMarginNote').textContent=m.ratio_note||'融資維持率與融資餘額是不同指標；未取得可驗證的擔保品市值及融資金額前，不顯示推估比率。';
  }
  function renderRisk() {
    const x=pack?.risk||{};
    $('monitorRiskDate').textContent='資料日期：'+(x.trade_date||'—');
    if(x.score==null){
      const regime=x.market_regime_score;
      $('monitorRiskGauge').innerHTML='<div class="monitor-risk-number">'+(regime==null?'—':fmt(regime,1))+'</div><div><strong>'+esc(x.market_regime_label||'風險模型待建立')+'</strong><p class="muted">這是既有市場環境分數，不是風險分數；風險模型尚未完成驗證。</p><span class="tag blue">風險分數 NOT RUN</span></div>';
      $('monitorRiskFactors').innerHTML=(x.factors||[]).map(f=>'<div class="list-row"><span>'+esc(f.name)+'</span><b>'+esc(f.value??'—')+'</b><small>'+esc(f.status||'')+'</small></div>').join('');
      return;
    }
    const n=Math.max(0,Math.min(100,Number(x.score))), label=x.label||'觀察中';
    $('monitorRiskGauge').innerHTML='<div class="monitor-risk-number">'+fmt(n,0)+'</div><div><strong>'+esc(label)+'</strong><p class="muted">0 代表較低風險；100 代表較高風險</p><div class="progress"><div style="width:'+n+'%"></div></div></div>';
    $('monitorRiskFactors').innerHTML=(x.factors||[]).map(f=>'<div class="list-row"><span>'+esc(f.name)+'</span><b>'+esc(f.value??'—')+'</b><small>'+esc(f.status||'')+'</small></div>').join('');
  }
  function renderStocks() {
    const list=readLocal().stocks;
    $('monitorStockList').innerHTML=list.length?list.map(id=>'<button class="monitor-symbol" data-monitor-symbol="'+esc(id)+'">'+esc(id)+'</button>').join('')+ '<button class="monitor-symbol remove" id="monitorRemoveStock">移除所選</button>':empty('請加入股票代號，建立監控清單。');
    const id=window.__monitorSelectedStock||list[0];
    const x=pack?.stocks?.[id];
    $('monitorStockDetail').innerHTML=id?(x?renderStockDetail(x,stockTab):'股票 '+esc(id)+' 尚無已發布的基本面／籌碼／技術資料。'): '選擇股票後顯示分析。';
    document.querySelectorAll('[data-monitor-symbol]').forEach(b=>b.onclick=()=>{window.__monitorSelectedStock=b.dataset.monitorSymbol;renderStocks()});
    if($('monitorRemoveStock'))$('monitorRemoveStock').onclick=()=>{const a=readLocal();a.stocks=a.stocks.filter(v=>v!==window.__monitorSelectedStock);writeLocal(a);window.__monitorSelectedStock=a.stocks[0];renderStocks()};
  }
  function renderStockDetail(x,tab) {
    const fields=tab==='fundamental'?['營收年增率','EPS','本益比','股價淨值比','殖利率']:tab==='chip'?['外資買賣超','投信買賣超','自營商買賣超','融資餘額','融券餘額']:['收盤價','MA5','MA20','MA60','RSI','MACD','5日漲幅','20日漲幅'];
    const values=x[tab]||{};
    const rows=fields.map(k => `<div class="list-row"><span>${esc(k)}</span><b>${esc(values[k] ?? '—')}</b></div>`).join('');
    return `<div class="list-row"><b>${esc(x.name || x.stock_id)}</b><small>${esc(x.trade_date || '')}</small></div>${rows}<p class="muted small">${esc(x.source || '')}｜${esc(x.note || '資料依官方公告更新')}</p>`;
  }
  function renderEtfs() {
    const list=readLocal().etfs;
    $('monitorETFDate').textContent='資料日期：'+(pack?.etf?.trade_date||'—');
    $('monitorETFList').innerHTML=list.length?list.map(id=>'<button class="monitor-symbol" data-monitor-etf="'+esc(id)+'">'+esc(id)+'</button>').join(''):'尚未加入 ETF。';
    const id=window.__monitorSelectedETF||list[0], x=pack?.etf?.items?.[id];
    $('monitorETFDetail').innerHTML=id?(x?[
      metric('市價',fmt(x.market_price),x.market_date||''),
      metric('淨值',fmt(x.nav),x.nav_date||''),
      metric('折溢價',x.premium_discount_pct==null?'—':fmt(x.premium_discount_pct)+'%',x.nav_source||''),
      metric('最近配息',fmt(x.latest_distribution),x.distribution_date||'')
    ].join('')+'<h4>主要成分股／持股比例</h4>'+((x.holdings||[]).length?x.holdings.map(h=>'<div class="list-row"><span>'+esc(h.name||h.stock_id)+'</span><b>'+fmt(h.weight_pct)+'%</b></div>').join(''):empty('尚無可驗證的最新成分股資料。')):'ETF '+esc(id)+' 尚無完整淨值／配息／成分股資料。'):'選擇 ETF 後顯示分析。';
    document.querySelectorAll('[data-monitor-etf]').forEach(b=>b.onclick=()=>{window.__monitorSelectedETF=b.dataset.monitorEtf;renderEtfs()});
  }
  function renderMeta() {
    const m=pack?.meta||{};
    $('monitorBatchStatus').textContent=pack?'資料批次 '+(m.batch_id||'—')+'｜整體資料日 '+(m.trade_date||'—')+'｜發布 '+(m.published_at||'—'):'尚未發布 data/market_monitor.json';
    $('monitorScheduleStatus').textContent=m.schedule_status||'每日 22:00 台灣時間批次排程尚未部署。';
    $('monitorSourceStatus').innerHTML=(m.sources||[]).map(s=>'<div class="list-row"><span>'+esc(s.name)+'</span><b>'+esc(s.status||'NOT RUN')+'</b><small>'+esc(s.trade_date||'')+' '+esc(s.note||'')+'</small></div>').join('')||'尚無資料來源驗證報告。';
  }
  async function load() {
    $('monitorBatchStatus').textContent='正在讀取雲端監控資料…';
    try { const r=await fetch(DATA_URL+'?v='+Date.now(),{cache:'no-store'}); if(!r.ok)throw Error('HTTP '+r.status); pack=await r.json(); renderMeta();renderIndex();renderChips();renderRisk();renderStocks();renderEtfs(); }
    catch(e) { pack=null;renderMeta();$('monitorIndexCards').innerHTML=empty('監控資料尚未發布：'+e.message);$('monitorChipCards').innerHTML=empty('等待每日資料管線建立。');$('monitorRiskGauge').innerHTML=empty('風險分數尚未建立。');renderStocks();renderEtfs(); }
  }
  function bind() {
    $('monitorIndexSelect')?.addEventListener('change',renderIndex);
    $('monitorRefreshBtn')?.addEventListener('click',load);
    $('monitorAddStockBtn')?.addEventListener('click',()=>{const id=$('monitorStockInput').value.trim();if(!/^\d{4,6}$/.test(id))return alert('請輸入 4–6 碼股票代號');const a=readLocal();if(!a.stocks.includes(id))a.stocks.push(id);writeLocal(a);window.__monitorSelectedStock=id;$('monitorStockInput').value='';renderStocks()});
    $('monitorAddETFBtn')?.addEventListener('click',()=>{const id=$('monitorETFInput').value.trim();if(!/^\d{4,6}$/.test(id))return alert('請輸入 4–6 碼 ETF 代號');const a=readLocal();if(!a.etfs.includes(id))a.etfs.push(id);writeLocal(a);window.__monitorSelectedETF=id;$('monitorETFInput').value='';renderEtfs()});
    document.querySelectorAll('[data-monitor-stock-tab]').forEach(b=>b.addEventListener('click',()=>{stockTab=b.dataset.monitorStockTab;document.querySelectorAll('[data-monitor-stock-tab]').forEach(x=>x.classList.toggle('active',x===b));renderStocks()}));
  }
  document.addEventListener('click',e=>{const b=e.target.closest('[data-view="monitor"],[data-goto="monitor"]');if(b)setTimeout(load,0);});
  document.addEventListener('DOMContentLoaded',bind,{once:true});
  window.MarketMonitor={load};
})();
