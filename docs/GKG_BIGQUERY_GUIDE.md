# GDELT GKG 2.0 + BigQuery：指定關鍵字歷史標題回補

## 僅使用這 9 個關鍵字

- 加權指數
- 台股
- 台灣經濟
- 006208
- 富邦台50
- 台積電
- 台灣央行
- 重貼現率
- 金管會

**收錄規則：** 解碼 PAGE_TITLE 後，只要標題內含上述任一完整字串才收錄。只在文章人物／機構辨識欄位出現、但標題沒有上述關鍵字的新聞，不收錄。也不加入英文同義詞或其他公司名稱。

## 測試區間

三天試跑（2023-01-01 至 2023-01-03）已完成時間驗證、標題去重及相關性分類。下一階段半年驗證範圍為 2023-01-01 至 2023-06-30；Colab 筆記本已將預設日期切換至半年區間。半年驗證通過後，才擴大至完整研究期間。

## Google Cloud 專案與費用保護

1. 使用 Google 帳號開啟 https://console.cloud.google.com/bigquery
2. 啟用 BigQuery Sandbox，建立或選擇 Cloud 專案。Sandbox 可在不提供信用卡的情況下查詢公開資料集。
3. 在 Colab 執行筆記本並授權 Google 帳號，輸入 Cloud Project ID。
4. 程式先對每個月份做 BigQuery dry run，估算掃描量。所有日期區間的估算總量超過預設 800 GiB 時，會在執行任何資料查詢前停止。
5. Sandbox 免費查詢額度為每月 1 TiB；實際可用額度仍要扣除同一專案／帳單帳戶當月已使用量。

## 獨立輸出

本次嚴格關鍵字資料使用新檔名，不會混入之前寬鬆規則產生的 714 筆資料：

- data/processed/gkg_keyword_only.sqlite3：SQLite 資料庫，可續跑並按 URL 去重。
- data/processed/gkg_keyword_only.csv：標題及中繼資料。
- data/processed/gkg_keyword_only_report.json：掃描量、筆數、每個關鍵字命中量及時間涵蓋率。

如果中途中斷，重新執行相同日期即可；既有 URL 不會重複新增。

## 日期欄位

- GKG DATE：來源文件發布日期時間。
- PAGE_PRECISEPUBTIMESTAMP：有提供時優先使用的高精度發布時間。
- best_available_published_at_utc：優先使用精確時間，缺少時退回 GKG DATE。
- publication_time_source：標示實際採用的欄位。

這些時間仍建議抽樣核對新聞原始頁面。
