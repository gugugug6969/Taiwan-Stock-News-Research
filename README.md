# Taiwan Financial News Archive

以歷史新聞回補為第一目標的台灣／美國財經新聞資料蒐集專案。第一階段範圍：**2023-01-01 至 2023-06-30**。

## 原則

- 先保存來源搜尋結果，再嘗試擷取原文；不把摘要當全文、不自行補寫缺漏內容。
- 每筆保留來源網址、來源名稱、原始發布時間、台北時間、擷取時間、搜尋群組與全文擷取狀態。
- 以 URL 正規化及標題／日期輔助去重；原始 JSONL 不覆寫。
- 失敗重試、每日切片、可續跑；同一天重跑不會重複新增相同 URL。
- 台灣新聞與美國總經新聞分開標記，不混成同一類。是否符合論文研究範圍，留待後續逐篇相關性審查。
- GDELT 是索引來源，不保證涵蓋所有媒體，也不保證每篇文章仍可讀取；全文擷取率必須實際統計。

## 資料來源與限制

目前歷史索引使用 GDELT DOC 2.1。它可依日期查詢歷史新聞，但搜尋結果不是完整新聞全集。文章全文由公開文章網址嘗試擷取，可能因付費牆、網站封鎖、文章下架或版型而失敗。程式會如實記錄 `fetch_status`，不會把搜尋摘要冒充全文。

## 在 GitHub Codespaces 執行

```bash
python -m pip install -r requirements.txt
python run.py --start 2023-01-01 --end 2023-06-30
```

小規模測試：
```bash
python run.py --start 2023-01-01 --end 2023-01-03 --max-articles-per-query-day 30
```

## 輸出

- `data/raw/gdelt_articles.jsonl`：逐筆索引原始紀錄（追加式）。
- `data/processed/news_archive.csv`：整合後資料。
- `data/processed/run_report.json`：本次執行統計。
- `data/processed/failures.jsonl`：文章全文擷取失敗紀錄。

欄位至少包含：`article_id`、`region_group`、`query_group`、`title`、`url`、`source_domain`、`published_at_source`、`published_at_taipei`、`collected_at_taipei`、`snippet`、`full_text`、`fetch_status`、`word_count`。

## GitHub Actions

Repository 的 Actions 頁面可手動啟動 `Historical news backfill`，輸入起訖日。工作流程使用每日切片與 SQLite/CSV 輸出；大量回補建議在 Codespaces 執行，以免受 Actions 執行時間限制。

## 研究資料界線

這個專案只負責新聞資料蒐集與保存，不執行情緒標註、不抓取 006208 行情、不執行交易訊號。台灣新聞與美國總經新聞分開保存，後續再依論文定義做相關性篩選。未找到相關新聞應由後續資料處理標為缺值，不可當成中性新聞。
