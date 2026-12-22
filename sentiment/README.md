# ChatGPT 網頁版新聞情緒標註流程

本模組採 **ChatGPT 網頁版人工分批分析**，不呼叫 OpenAI API、不需要 API Key，也不會自動操作 ChatGPT 網頁。Python 負責產生批次、匯入結果、驗證及建立每日特徵。

## 分析定義
- Positive = 1：對台灣整體股票市場可能正面。
- Neutral = 0：影響不明確、有限、資訊不足或正負抵銷。
- Negative = -1：對台灣整體股票市場可能負面。
- 固定判讀指令：本目錄的 `PROMPT.md`。論文正式標註期間不得任意修改；若修改，必須記錄版本並重新評估一致性。

## 1. 產生批次

先確認新聞蒐集已完成或已產生可用資料，再執行：

```bash
python sentiment/prepare_sentiment_batches.py --input data/raw/historical_news_raw.csv --batch-size 25
```

預設輸出至 `data/sentiment/batches/`，按市場及新聞發布年份分開，每個 CSV 最多 25 篇。輸入文字優先採正文，其次摘要，最後標題。沒有可用文字的新聞不會送去標註，會列入 skipped report。

## 2. 在 ChatGPT 網頁版分析

1. 開啟 `sentiment/PROMPT.md`，完整複製固定指令。
2. 上傳一個批次 CSV，貼上固定指令，要求只回傳 CSV。
3. 將回覆存成 UTF-8 CSV，例如 `batch_0001_result.csv`。
4. 不要將不同批次的結果混在同一份檔案。
5. 不要在 2026 樣本外資料上修改 Prompt、分類規則或模型選擇。

建議先以每批 20–30 篇試跑，檢查輸出是否完整，再決定批次大小。網頁版使用額度、檔案上傳限制依帳戶方案而異。

## 3. 匯入與驗證

```bash
python sentiment/import_sentiment_results.py \
  --batch data/sentiment/batches/實際批次檔.csv \
  --result batch_0001_result.csv
```

匯入程式會檢查：news_id 是否屬於該批次、是否重複或遺漏、標籤與分數是否一致。通過後追加至 `data/sentiment/validated/sentiment_labels.csv`。同一 news_id 不可重複匯入。

## 4. 建立每日情緒特徵

```bash
python sentiment/build_daily_features.py \
  --news data/raw/historical_news_raw.csv \
  --labels data/sentiment/validated/sentiment_labels.csv
```

輸出至 `data/sentiment/features/daily_sentiment_features.csv`，按台灣發布日期、市場及 query_id 分組，計算新聞數、三類數量、平均情緒分數、淨情緒分數及各類占比。

## 研究防錯
- 以 `published_at_taipei` 的日期作為台灣交易日對齊基礎；原始 UTC 與原始發布時間仍保留。
- 新聞若在當日收盤後發布，不可直接當成當日收盤前可用資訊。正式預測應依明確的資訊截止時間做 lag／交易日對齊。
- 2026 年為樣本外期間。可以依事先凍結的同一套規則產生標籤，但不可用 2026 結果調整 Prompt、分類規則、特徵或模型。
- ChatGPT 網頁版不是 API；每批須人工上傳及保存輸出。保留原始批次、ChatGPT 原始回覆、匯入結果、Prompt 版本與人工抽樣稽核紀錄。
- ChatGPT 分類是研究標註，不代表客觀真值。應抽樣人工複核，報告一致性與分類指標。
- 新聞來源本身的歷史涵蓋率仍須另外驗證；情緒標註不能補足爬蟲缺漏。
