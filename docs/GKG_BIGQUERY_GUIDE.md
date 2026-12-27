# GDELT GKG 2.0 + BigQuery 歷史標題回補

## 目的

這是一條獨立的歷史新聞來源流程，不會覆蓋舊的 GDELT DOC API 資料。它透過 BigQuery 公開資料集查詢 GDELT GKG 2.0 的歷史紀錄，擷取文章標題、網址、來源網域及發布時間欄位。

GKG 2.0 的 Extras 欄位自 2019-09 起包含 PAGE_TITLE。非 ASCII 標題在來源中以 HTML numeric entities 編碼，本程式會解碼。

## 先跑三天測試

Colab 筆記本預設日期為 2023-01-01 至 2023-01-03。確認輸出品質與掃描量後，再將日期改成 2023-01-01 至 2023-06-30。

## Google Cloud 專案與費用保護

1. 使用 Google 帳號開啟 https://console.cloud.google.com/bigquery
2. 啟用 BigQuery Sandbox，建立或選擇一個 Cloud 專案。Sandbox 可在不提供信用卡的情況下查詢公開資料集。
3. 在 Colab 執行筆記本並授權 Google 帳號，輸入 Cloud Project ID。
4. 程式會先對每個月份做 BigQuery dry run，估算掃描量。所有日期區間的估算總量超過預設 800 GiB 時，會在執行任何資料查詢前停止。
5. Sandbox 免費查詢額度為每月 1 TiB，但實際可用額度仍要扣除同一專案／帳單帳戶當月已使用量。此流程不建立 BigQuery 資料表，只查詢公開資料並下載結果。

## 執行與輸出

- data/processed/gkg_archive.sqlite3：可續跑、以 URL 去重的本機 SQLite 資料庫。
- data/processed/gkg_archive.csv：整合標題資料。
- data/processed/gkg_run_report.json：估算掃描量、實際查詢工作 ID、處理筆數及發布時間涵蓋率。

如果中途中斷，重新執行相同日期即可；已寫入 SQLite 的網址不會重複新增。

## 日期欄位定義

- GKG DATE：依 GDELT GKG 2.1 codebook，代表新聞來源文件的發布日期時間。
- PAGE_PRECISEPUBTIMESTAMP：GDELT 從文章中擷取的高精度發布時間；有提供時，程式優先使用此欄位。GDELT 表示其會將媒體當地時間轉換成 UTC。
- best_available_published_at_utc：優先使用 PAGE_PRECISEPUBTIMESTAMP，缺少時才退回 GKG DATE。
- publication_time_source：清楚標示實際採用哪一個欄位。

這些是 GDELT 從來源文件取得的時間資訊，仍建議抽樣核對原始新聞頁面。不同網站的日期標記品質可能有差異。

## 研究範圍與涵蓋限制

本流程沿用專案現有的四組查詢方向，並在標題及 GKG 辨識的人名／機構名稱欄位比對。GKG 是經過機器辨識的全球新聞索引，並非台灣財經新聞完整全集；標題、實體辨識和關鍵字都可能造成漏收或誤收。應先人工抽查三天結果，不能直接視為完整論文樣本。
