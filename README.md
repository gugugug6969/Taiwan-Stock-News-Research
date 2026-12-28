# Taiwan Financial News Archive

本專案用於回補台灣／美國財經新聞索引。第一階段範圍：**2023-01-01 至 2023-06-30**。

## 原則

- 標題與中繼資料蒐集為輕量流程；只抓標題時不安裝全文擷取套件。
- 保存 GDELT 搜尋結果與來源欄位，不把摘要當全文、不自行補寫缺漏內容。
- 每筆保留來源網址、來源網域、原始發布時間、台北時間、擷取時間及搜尋群組。
- 原始 JSONL 採追加寫入；使用文章識別碼去重，不覆寫既有資料。
- 每批結果完成後立即 flush，降低中途停止時遺失已蒐集資料的風險。
- 網路查詢採有限平行工作、全域速率控制及 429／暫時性錯誤退避；資料寫入仍按固定順序執行，避免同一篇新聞命中多個群組時歸屬不穩定。
- 台灣新聞與美國總經新聞分開標記；是否符合論文研究範圍，留待後續相關性審查。

## 資料來源與限制

歷史索引使用 GDELT DOC 2.1。搜尋結果不是完整新聞全集。ArtList 每次最多回傳 250 筆；單次查詢若達上限，可能無法涵蓋該日所有符合條件的文章。全文擷取可能因付費牆、網站封鎖、文章下架或版型而失敗。程式會記錄 fetch_status，不會把摘要冒充全文。

## 執行：只抓標題與中繼資料（建議）

    python -m pip install -r requirements.txt
    python run.py --start 2023-01-01 --end 2023-06-30 --skip-full-text

預設使用 6 個工作執行緒，所有工作合計最多每秒 1.5 次 GDELT 請求；遇到 API 限流時會依 Retry-After 暫停重試。可用 --workers（1–10）及 --requests-per-second（大於 0、最多 5）調整，不建議任意提高請求速率。

小規模測試：

    python run.py --start 2023-01-01 --end 2023-01-03 --max-articles-per-query-day 30 --skip-full-text

## 選用：下載文章全文

只有需要全文時才安裝額外套件：

    python -m pip install -r requirements-full-text.txt
    python run.py --start 2023-01-01 --end 2023-01-03

## 輸出

- data/raw/gdelt_articles.jsonl：逐筆索引原始紀錄（追加式）。
- data/processed/news_archive.csv：整合後資料。
- data/processed/run_report.json：本次執行統計，包含耗時、查詢錯誤與新增筆數。
- data/processed/failures.jsonl：查詢或全文擷取失敗紀錄。

本專案只負責新聞資料蒐集與保存，不執行情緒標註、不抓取 006208 行情、不執行交易訊號。未找到相關新聞應由後續資料處理標為缺值，不可當成中性新聞。


## 新增：GDELT GKG 2.0 + BigQuery 歷史標題流程

另有一套獨立的 GKG BigQuery 流程。2023-01-01 至 2023-01-03 三天試跑已完成時間驗證、標題去重及相關性分類；下一階段為 2023-01-01 至 2023-06-30 半年驗證。請依照 docs/GKG_BIGQUERY_GUIDE.md 使用 Colab 筆記本。這套流程不會與 DOC API 資料直接混合，並會分開保留 GKG DATE 與 PAGE_PRECISEPUBTIMESTAMP，清楚標示採用的發布時間來源。


## GKG 嚴格關鍵字回補

GKG BigQuery 流程現已改成只比對標題中的 9 個指定字串：加權指數、台股、台灣經濟、006208、富邦台50、台積電、台灣央行、重貼現率、金管會。不使用文章人物／機構辨識欄位，也不加入英文同義詞。新結果寫入 gkg_keyword_only.sqlite3 / gkg_keyword_only.csv，與舊的寬鬆候選資料分開保存。

## 新增：新聞資料品質分層

BigQuery 標題回補完成後，Colab 會自動執行 `scripts/build_news_quality_layers.py`，另外產生：

- `gkg_keyword_only_timestamp_validated.csv`：只保留時間有效且未發現時間衝突的新聞，新增時間差、時間驗證狀態及採用時間。
- `gkg_keyword_only_title_dedup.csv`：標題正規化後的代表列檢視表；不覆寫原始資料，也不做語意合併。
- `gkg_keyword_only_relevance_review.csv`：只包含有效時間新聞的相關性審查模板；初始狀態為「待人工判斷」，不自動產生情緒分數。
- `gkg_keyword_only_rejected_bad_time.csv`：缺少時間或時間衝突的排除稽核表，不進入後續分析。
- `gkg_keyword_only_quality_report.json`：時間驗證與重複標題統計。

時間規則：PAGE_PRECISEPUBTIMESTAMP 與 GKG DATE 相差超過 24 小時時，整筆排除，不以 GKG DATE 覆蓋異常；PAGE 與 GKG DATE 均缺失或無法解析時也排除。沒有 PAGE 時間但 GKG DATE 有效者可保留。排除資料另存稽核表，不進入去重、相關性審查及情緒分析。GKG DATE 是 GDELT metadata，並非新聞網站獨立核實時間。標題去重只處理 Unicode 正規化、大小寫及空白，不會自動合併語意相似或跨站轉載文章。
