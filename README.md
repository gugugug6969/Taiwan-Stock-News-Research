# Taiwan Stock News Research

論文專用資料蒐集專案：蒐集美國總經／利率新聞、台灣整體市場新聞，以及經濟日曆資料，供後續人工檢查、情緒標註與模型分析。

## 研究設定
- 標的：006208（價格資料另行匯入）
- 訓練期間：2023-01-01 至 2025-12-31
- 樣本外驗證：2026-01-01 至 2026-12-31
- 市場：美國、台灣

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

## B. 指定歷史日期區間新聞搜尋
```python
from historical_news_search import crawl_date_range
rows = crawl_date_range(
    query='"Federal Reserve" OR Fed OR FOMC interest rates inflation jobs GDP',
    market="US", start="2023-01-01", end="2023-01-31",
    window_days=7
)
``
注意：Google News RSS 的日期搜尋只是候選新聞發現方式，搜尋索引不保證完整，不能把缺漏當成沒有新聞。正式論文資料需另行驗證歷史涵蓋率及來源授權。

## C. 歷史經濟日曆
先設定環境變數 `TE_API_KEY`，再執行：
```bash
python economic_calendar_run.py --start 2023-01-01 --end 2026-12-31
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
- `calendar_tradingeconomics.py`：Trading Economics 歷史日曆 API。
- `economic_calendar_run.py`：按月份切片下載日曆。
- `docs/DATA_SOURCE_LIMITATIONS.md`：資料來源限制與防止未來資訊偏誤。
- `tests/test_crawler_helpers.py`：日期切片單元測試。

## 後續工作
1. 驗證新聞來源 2023–2026 實際涵蓋率與授權。
2. 取得並驗證 Trading Economics PIT 權限與欄位意義。
3. 增加可恢復的逐區間 checkpoint、原始回應備份及錯誤重試。
4. 加入官方台灣經濟資料來源、品質報表與人工標註匯出。
