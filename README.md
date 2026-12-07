# 台股 AI 智慧投資儀表板 V1.9.13

## V1.9.13 新增：全球資金流向與台股產業預警
- 美股產業 ETF 輪動排名：依 5 日動能、20 日動能與相對 S&P 500 強弱計算規則式輪動分數。
- 市場風險燈號：整合 VIX、S&P 500、NASDAQ 100、費城半導體及 10 年期美債殖利率，顯示 0–8 分風險觀察分數與分級。
- 美股與台股產業連動觀察：以 ETF 與台股產業分類建立觀察映射，顯示兩邊近 5／20 日表現及台股 TOP 10 入榜股票。
- 台股產業歷史快照摘要：顯示本機已保存快照天數、最新資料日、領先產業與歷史起點。
- 美股整體 `trade_date` 改以主要美股指數中最常見的交易日期為準；美元指數或其他商品較新的日期不會覆蓋主要股市日期。每個商品仍保留自己的 `date`。
- 新增模組只屬市場觀察與產業分類，不修改既有個股短線／波段評分公式。

## 計算方式與限制
- ETF 輪動分數 = 5 日報酬 × 35% + 20 日報酬 × 35% + 相對 S&P 500 20 日強弱 × 30%。這是排序指標，不是預期報酬。
- 風險燈號採規則式加分，依 VIX、主要指數跌幅、半導體走勢及殖利率變化評估；不構成預測或買賣指令。
- 跨市場對照是產業關聯映射，不代表因果；ETF 成分與台股產業分類不是一對一。
- 台股產業分類優先使用來源欄位，缺漏時使用代號／名稱關鍵字暫定分類，未能辨識者列為未分類。
- 產業快照保存在每個瀏覽器的 localStorage，並非雲端共用；不同裝置需各自累積。只有使用者開啟頁面且當日已有 TOP 10 資料時才會記錄。
- 三年個股日K不等於三年產業排名歷史。本版不偽造過去逐日產業排名，產業快照自部署後開始累積。

## 更新方式
1. 將 ZIP 內容更新至原 GitHub Repository，保留原有設定及 `data/history/`。
2. 確認 `.github/workflows/daily-us-market.yml` 正常啟用，手動執行一次以更新 `data/us_market.json`。
3. 重新整理網站；手機 PWA 若仍顯示舊版，關閉後重新開啟，等待 Service Worker 更新。
4. 進入「美股／產業輪動」查看 ETF 輪動排名、風險燈號及跨市場映射。

## 原有功能保留
本版以已驗收的 V1.9.12 為基礎，保留台股官方行情更新、日期一致性保護、既有 TOP 10 個股評分、K 線、三年回測、本機 IndexedDB、PWA、Supabase、自選清單、FinMind 歷史建庫與原 GitHub Actions 工作流程。

---

# 台股 AI 智慧投資儀表板 V1.9.12

## V1.9.12 新增：美股大盤與台股產業輪動
- 新增「美股／產業輪動」頁面：S&P 500、NASDAQ、道瓊、NASDAQ 100、Russell 2000、費城半導體。
- 風險指標：VIX、美國 10 年期公債殖利率、美元指數。
- 產業 ETF：SOXX、SMH、XLK、XLC、XLF、XLI、XLE、XLY、XLP、XLV、XLU、IWM；顯示 1／5／20 日報酬及相對 S&P 500 強弱。
- 新增台股 TOP 10 產業集中度、短線／波段分數、均量比與產業強度指數。
- 產業強度為新分析指標，不修改既有個股短線／波段評分公式。
- 產業分類優先使用資料欄位；欄位缺漏時以代號／名稱關鍵字暫定，未能辨識者列為未分類。
- 本機每日族群快照自 V1.9.12 上線後累積於 localStorage；跨裝置不會自動共用。
- 新增 GitHub Actions `.github/workflows/daily-us-market.yml`，每日抓取美股收盤快照至 `data/us_market.json`。

## 美股資料來源限制
Yahoo Finance chart endpoint 為免費但非官方 API，可能限流或改版。若更新失敗，工作流程不會覆寫舊資料。美股數據是日線收盤，不是盤中即時報價；請以 JSON 中的 `trade_date` 判斷日期。不同市場交易日可能不同。

## 三年歷史分析說明
本版可利用原有本機日K資料計算個股歷史技術狀態；但完整的「三年逐日產業排名快照」需要每日保存當日排名與分類歷史。該快照從 V1.9.12 開始逐日累積，舊資料不會被臆造或回填成歷史產業排名。若原有歷史日K沒有可靠產業欄位，三年產業分類結果需另行匯入正式產業對照表。

## 更新方式
1. 將 ZIP 內容更新至原 GitHub Repository，保留既有 Repository 設定。
2. 確認 GitHub Actions 中 `Daily US market snapshot` 已啟用；可手動執行一次 `workflow_dispatch`。
3. 確認 `data/us_market.json` 產生美股資料後，重新整理網站。首次更新前美股區塊會顯示等待資料。
4. 手機 PWA 若仍顯示舊版，關閉後重新開啟；必要時在瀏覽器重新載入網站以更新 Service Worker。

## 原有功能保留
本版本以 V1.9.11 為基礎，保留既有台股官方行情更新、日期一致性保護、排名、K線、三年回測、本機 IndexedDB、PWA、Supabase、自選清單及其他既有工作流程。沒有變更 `build_ranking.py` 的既有個股評分公式。


---

# 台股 AI 智慧投資儀表板 V1.6.5 Phone Only（第一階段可執行原型）

## 目標規格
- Phone only：不需要家用電腦常駐運算。
- free first：靜態 PWA 可免費託管；不使用付費 AI API。
- phone only storage：股票資料、FinMind Token、掃描與回測紀錄存在手機瀏覽器 IndexedDB。
- daily：以日線收盤資料更新，不提供券商等級即時行情。
- important alerts：App 開啟時顯示重要突破／追高／低流動性訊號。真正關閉 App 後的可靠背景推播需額外 Push Server，本免費純手機版不承諾背景推播。

## 目前原型已實作
- PWA 手機自適應介面、離線 Shell 快取。
- IndexedDB 本機資料庫、完整 JSON 備份／還原、OHLCV CSV 匯入／匯出。
- FinMind API Token 本機保存；TaiwanStockInfo 股票池更新；TaiwanStockPrice 日K分批更新與本機 500 次／滾動 60 分鐘保守請求限制、續掃游標。
- 規則引擎：MA5/20/60、RSI、MACD、KD、ATR、量比、20 日平均成交金額、短線／波段分數、低流動性、突破及追高警示。
- 短線／波段 TOP 20、進場區／停損／第一與第二目標／R-R、K線圖、型態候選、KD 條件掃描、規則式研究報告。
- 三年回測入口：對手機已保存的歷史日K執行短線／波段規則回測，納入手續費、證交稅及滑價，匯出交易明細。

## 尚未完成／重要限制
1. 這是 V1.6.5.0 手機端可執行移植原型，不宣稱已完成 V1.6.4 所有模組的逐欄位完全等價移植。法人／融資融券／基本面模組目前可讀取已保存資料，但專用資料下載 UI 與原版所有報表仍需下一階段補齊。
2. FinMind API 直接從手機瀏覽器呼叫可能受到 CORS、瀏覽器或網路環境限制。若連線失敗，可匯入 CSV；不要使用不可信任的公開 CORS Proxy，避免 Token 外洩。
3. FinMind Token 存在手機 IndexedDB，僅供個人使用；同源 JavaScript 可讀取，不等同硬體安全金鑰保管。
4. 全市場首度建立三年日K資料需大量 API 呼叫，免費額度不可能瞬間完成。請分批更新，並遵守供應商授權及額度規則。
5. 本機 IndexedDB 會受手機瀏覽器儲存政策、清除網站資料及裝置空間影響。重要資料必須定期匯出 JSON 備份；若「phone only」代表資料絕不離開手機，請勿將備份上傳雲端。
6. 三年回測只對手機已保存資料進行。若沒有完整三年資料，結果不能稱為完整三年回測。現有原型回測尚未完整重現原版所有撮合細節、除權息調整、下市股歷史股票池、漲跌停排隊、部分成交及資金占用模型；需與 V1.6.4 原始回測逐筆驗證後才能作正式績效參考。
7. PWA 推播：本版重要訊號在 App 開啟時顯示。iOS／Android 關閉 App 後的背景推播通常需要 Push Server／通知服務；在「免費、純手機資料」條件下不提供可靠背景推播。

## 免費部署（GitHub Pages）
1. 建立私人或公開 GitHub repository（若使用公開 repository，請注意本資料夾只有程式，不要加入任何 Token 或個人資料）。
2. 上傳 `index.html`、`styles.css`、`app.js`、`manifest.webmanifest`、`sw.js`。
3. Repository → Settings → Pages → Deploy from a branch → 選 `main` 與 `/root` → Save。
4. 等待 GitHub Pages 提供 HTTPS 網址後，用手機 Chrome／Safari 開啟。
5. Android Chrome：瀏覽器選單 → 安裝應用程式／加入主畫面。iPhone Safari：分享 → 加入主畫面。
6. 第一次開啟先在「設定」測試 FinMind API；若瀏覽器回報 CORS，改用行情 CSV 匯入，不要把 Token 貼到公開 Issue 或程式碼。

## 從 V1.6.4 搬移舊 SQLite 歷史資料（一次性，可選）
1. 將本專案中的 `匯出舊版SQLite供手機匯入.py` 複製到有 `stock_dashboard.db` 的 V1.6.4 資料夾，或直接使用完整路徑。
2. 在 Windows PowerShell 執行：`py 匯出舊版SQLite供手機匯入.py "C:\你的資料夾\stock_dashboard.db"`。
3. 產生 `phone_migration_prices.csv` 後，透過 USB、AirDrop 或你信任的方式傳到手機。
4. 在手機 PWA 的「設定 → 匯入 OHLCV CSV」匯入。資料匯入後，回測與掃描只在手機執行。
5. 此工具只匯出日K，不匯出 FinMind Token；法人／融資融券及財報快取需另行匯出或重新取得。

## CSV 格式
至少需要欄位：`date,stock_id,stock_name,open,max,min,close,Trading_Volume,Trading_money`。可使用常見同義欄名：`high/low/volume/amount` 或中文欄名 `日期/代號/股票/開盤價/最高價/最低價/收盤價/成交量/成交金額`。

## 本機測試
可使用任一靜態 HTTPS hosting。若要在電腦本機測試，可在專案資料夾執行 `python -m http.server 8000`，但此方式僅供測試；手機正式安裝 PWA 需要 HTTPS 或 localhost secure context。

## 來源程式
本原型以使用者提供的 V1.6.4 `app.py`、`all_market.py` 與 README 功能規格為移植依據。短線／波段評分、流動性門檻、追高警示及突破規則依 V1.6.4 `score_one_stock` 邏輯移植為 JavaScript；手機版資料層改用 IndexedDB。


## V1.6.7 歷史資料建庫修正
請參閱 `README_V167_ANDROID.md`。本版新增雲端 FinMind 歷史建庫 workflow，Token 必須設定為 GitHub Actions Secret `FINMIND_TOKEN`。


## V1.8.3
請參閱 `README_V183_CANONICAL_TOP10.md`：共用雲端 TOP 10、K 線自動重繪及成交量／MACD／KD 指標面板。


## V1.9.2
雙模式行情：盤中嘗試 TWSE MIS 最新成交價，失敗時明確回退最新官方收盤價；技術指標、評分公式及日 K 歷史資料維持不變。詳見 `README_V192_DUAL_PRICE_MODE.md`。
