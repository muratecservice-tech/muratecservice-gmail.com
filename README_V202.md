# Taiwan Stock AI Dashboard V2.0.2

## 版本定位
V2.0.2 是 V2.0.1 的品質改善版，僅更新獨立 V2 引擎與文件；V1.9.9 原始排名、資料及前端不在本次修改範圍。

## 本版變更
1. **完整官方分類優先**：不再從舊版 TOP10 摘要推導產業分類；改為直接呼叫既有 `build_industry_strength.py` 的官方 SFB/TWSE 發行人產業 CSV 取得完整代碼對照，並保留既有關鍵字分類作為備援。
2. **分類品質揭露**：輸出分類來源、已分類數、未分類數及分類覆蓋率。
3. **產業樣本分級**：少於 5 檔為「樣本不足」；5–9 檔為「低樣本觀察」；10 檔以上才列為正式觀察。
4. **極端成交金額成長率防護**：產業分數中的成交金額成長貢獻採 -200% 至 +300% 有界值；原始成長率仍保留於輸出供診斷。
5. **GitHub Actions 相容性更新**：升級 checkout 與 setup-python Actions 主要版本，以對應 Node.js 24 執行環境。
6. **新增品質閘門測試**：涵蓋產業樣本門檻與極端成交金額成長率上限。

## 明確限制
- TPEx 當日快照已可取得，但 TPEx 歷史日K資料端點與欄位尚未完成正式驗證及回補，因此本版仍不把 TPEx 股票混入歷史評分。
- TWSE 歷史資料仍受既有 history shards 覆蓋期間與標的範圍限制。
- 官方分類 CSV 若下載失敗，系統會使用既有關鍵字備援分類；JSON 會標示分類來源與覆蓋率，不將備援分類宣稱為官方分類。
- `validation_report.json` 的 `20d_liquidity_filter=NOT_RUN` 描述的是當日快照候選清單；`sector_rankings.json` 的20日成交金額門檻則由歷史日K評分流程執行，兩者不是同一個資料流程。
- 任何本地測試通過不代表 GitHub Actions、官方 API 或 TPEx 歷史回補已通過；部署後需以 Actions 實際結果驗收。

## 部署方式
建議先建立 GitHub 測試分支 `v2.0.2-quality-gates`，更新下列檔案後執行 Actions：
- `engines/build_sector_rankings_v2.py`
- `tests/test_v202_quality_gates.py`
- `.github/workflows/selection-engine-v2-phase1.yml`
- `README_V202.md`
- `V2.0.2_CHANGELOG.md`
- `V2.0.2_TEST_REPORT.md`

V1.9.9 輸出保持不變；Workflow 僅發布 `data/v2/`。
