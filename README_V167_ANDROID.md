# 台股 AI V1.6.7 Android：雲端歷史建庫修正版

## 本版修正
- 手機端不再直接呼叫 FinMind 歷史 API，避免 Android Chrome 遇到 CORS／HTML 回應時 JSON parse error。
- 新增 GitHub Actions `TWSE historical backfill`，使用 Repository Secret `FINMIND_TOKEN` 在雲端下載歷史日 K。
- 1100 檔股票分成 4 批（350、350、350、其餘），每次只執行一批；批次間至少等待 60 分鐘，遵守 FinMind 文件所列 token 每小時 600 次限制。
- 歷史資料以 gzip NDJSON 分批儲存於 `data/history/part-XXX.jsonl.gz`，手機解壓後分 1000 筆寫入 IndexedDB，不覆蓋既有資料。
- 手機「下載／同步已完成的歷史日 K」只會匯入 manifest 已列出的批次；重複同步可安全覆蓋相同 stock_id + date 的紀錄。

## GitHub 設定
1. Repository → Settings → Secrets and variables → Actions → New repository secret。
2. Name 輸入 `FINMIND_TOKEN`，Value 貼上 FinMind Token，按 Add secret。Token 不可寫進任何程式檔或公開 Commit。
3. 上傳並覆蓋本包的 `app.js`、`index.html`、`sw.js`；新增 `cloud_history.py`、`.github/workflows/history-backfill.yml`、`README_V167_ANDROID.md`。
4. Settings → Actions → General → Workflow permissions 選 Read and write permissions。
5. Actions → TWSE historical backfill → Run workflow，選 batch 0，執行成功後等待至少 60 分鐘，再依序執行 1、2、3。
6. 若 workflow 失敗，先查看錯誤 log；不要在同一小時內連續跑多批，避免 402 額度錯誤。
7. 完成後 Code → `data/history/manifest.json` 應列出 4 個 parts。

## 手機同步
1. 用原本 GitHub Pages 網址開啟台股 AI。
2. 進入設定 →「下載／同步已完成的歷史日 K」。
3. 等待所有已完成批次匯入。手機資料會追加／更新，不會清除既有 IndexedDB、Token 或回測紀錄。
4. 回到個股進場決策輸入股票代號，確認歷史日 K 筆數足夠後再執行評估。

## 重要限制
- FinMind 官方文件目前說明 token 使用者每小時請求上限為 600；本包每批最多 350 檔，仍建議批次間隔至少 60 分鐘。實際額度依帳號方案與當時服務狀況為準。
- 歷史區間約近 1100 個日曆日，約對應 750 個交易日；實際筆數因個股上市時間、停牌與無成交而異。
- 本流程下載的是 FinMind `TaiwanStockPrice` 未還原日價；除權息調整資料若用於長期報酬回測，應另評估 `TaiwanStockPriceAdj`。
- 手機端仍需在前景按同步按鈕；同步後資料存於 IndexedDB。此版不提供 App 完全關閉時背景下載。
- 原本 `FINMIND_TOKEN` 若曾存在手機 IndexedDB，仍留在原裝置；本版雲端建庫只讀取 GitHub Actions Secret，不會把 Token 放進 JSON 檔。
