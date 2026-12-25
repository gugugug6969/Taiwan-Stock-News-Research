# 固定新聞來源與蒐集方式

本專案先固定使用 config/news_sources.json 中的來源，不為了增加篇數無限制擴張來源。

A 軌：
- 中央社產經證券 RSS
- MoneyDJ 財經新聞 RSS
- Yahoo 股市台股動態 RSS

B 軌：
- Federal Reserve Monetary Policy RSS
- US BLS CPI RSS
- US BLS Employment Situation RSS
- US BEA News Releases RSS

RSS 只作為增量候選發現，並非歷史新聞完整檔案。每筆候選資料先存為 pending；必須再依交易日窗口、台灣時間換算及研究範圍逐篇審核，才能標記 eligible 並進行情緒分析。不得將 RSS 回傳的所有內容直接視為研究樣本。

蒐集器會保存實際 collected_at、原始 RSS 回應與 SHA-256，並保留來源發布時間。沒有可驗證發布時間時標記 unknown。歷史回溯不可使用 RSS 作為完整 archive。

GitHub Actions 每週日到週四 UTC 21:30（台灣時間週一到週五 05:30）輪詢來源，將標準化候選紀錄以 JSONL 保存到 data/records；原始回應保留於執行環境，不提交原始網頁全文。SQLite 是本機可重建的查詢資料庫，JSONL 是版本化的持久紀錄。情緒標註仍需逐篇研究判讀，不由 RSS 程式自動猜測。
