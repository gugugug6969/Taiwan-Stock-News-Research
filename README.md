# Taiwan Stock News Research

論文專用資料蒐集專案：蒐集美國總經／利率新聞、台灣整體市場新聞，以及經濟日曆資料，供後續人工檢查、情緒標註與模型分析。

## 研究設定
- 標的：006208（價格資料另行匯入）
- 訓練期間：2023-01-01 至 2025-12-31
- 樣本外驗證：2026-01-01 至 2026-12-31
- 市場：美國、台灣

## 一鍵建立環境與驗證
在 Codespaces 拉取分支後執行：

```bash
python scripts/rebuild_project.py
```

此命令會建立資料目錄、安裝 requirements、編譯程式並執行單元測試；**不會啟動爬蟲、不會呼叫付費 API，也不會上傳或刪除 Google Drive 資料。**

## 安裝
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## A. 近期新聞 RSS MVP
```bash
python main.py --mode sample --days 7
``
此功能只適合近期測試，不代表歷史新聞完整。

## B. 歷史新聞日期區間蒐集（可斷點續跑）
```bash
python historical_news_run.py --start 2023-01-01 --end 2026-12-31 --window-days 7
``
- 每個搜尋日期區間完成後立即追加 CSV、保存原始 RSS XML 與 JSON 進度檔。
- 中斷後再次執行會跳過已完成區間。
- 原始新聞輸出：`data/raw/historical_news_raw.csv`
- 原始 RSS：`data/source_responses/{us_news,tw_news}/{query_id}/`。\n- 進度檔：`data/state/historical_news_state.json`
- 錯誤紀錄：`data/logs/historical_news_errors.csv`

**重要：** Google News RSS 日期搜尋只是候選新聞發現方式，搜尋索引不保證完整。不能把缺漏當成沒有新聞，也不能把這個輸出直接宣稱為完整歷史新聞母體。正式論文資料需驗證來源歷史涵蓋率及授權。

## C. 歷史經濟日曆
先設定環境變數 `TE_API_KEY`，再執行：
```bash
python economic_calendar_run.py --start 2023-01-01 --end 2026-12-22
``
預設查詢美國與台灣，輸出 `data/raw/calendar_history.csv`。Trading Economics API 需要有效 API 權限。歷史回傳中的 Forecast/Previous 不應自動視為當時市場可見的 PIT 數值；本程式預設標記為 `historical_response_pit_not_verified`。

## 研究防錯
- 所有時間戳記須保留原始時區，轉成台北時間時另建欄位。
- 只允許使用預測時點已公開的新聞與經濟資料。
- 2026 年只作樣本外驗證，不得用來調參、挑特徵或修改情緒標註規則。
- 經濟數據後續修訂不可回填成原始公布值。
- 不可因 RSS 搜尋回傳 0 筆就判斷該區間沒有新聞。

## 檔案
- `news_crawler.py`：近期 RSS 搜尋。
- `historical_news_search.py`：歷史日期區間 RSS 候選搜尋。
- `historical_news_run.py`：歷史新聞批次與斷點續跑。
- `calendar_tradingeconomics.py`：Trading Economics 歷史日曆 API。
- `economic_calendar_run.py`：按月份切片下載日曆。
- `docs/DATA_SOURCE_LIMITATIONS.md`：資料來源限制與防止未來資訊偏誤。\n- `docs/BACKUP_AND_RESTORE_TW.md`：Google Drive＋本機雙重備份與還原。\n- `scripts/backup_data.py`：建立含 SHA-256 清單的資料備份 ZIP，可選擇上傳 Google Drive。
- `tests/test_crawler_helpers.py`：日期切片單元測試。

## 後續工作
1. 驗證新聞來源 2023–2026 實際涵蓋率與授權。
2. 取得並驗證 Trading Economics PIT 權限與欄位意義。
3. 加入原始回應備份、品質報表與人工標註匯出。
4. 加入台灣官方經濟資料來源。

## 操作手冊
Windows 與 Google Colab 的逐步操作、安裝方式、API Key 安全設定及小樣本測試，請看 [docs/QUICK_START_TW.md](docs/QUICK_START_TW.md)。

## 自動測試
GitHub Actions workflow 位於 `.github/workflows/tests.yml`，會安裝依賴、編譯 Python 檔案並執行 unittest。
