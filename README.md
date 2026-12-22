# Taiwan Stock News Research

論文專用資料蒐集專案：蒐集美國總經／利率新聞、台灣整體市場新聞，以及可取得的經濟日曆資料，供後續人工檢查、情緒標註與模型分析。

## 研究資料邊界
- 標的：006208（價格資料另行匯入，不由新聞爬蟲推算）
- 訓練期間：2023-01-01 至 2025-12-31
- 樣本外驗證：2026-01-01 起；不得將驗證期之後的資訊回填到預測特徵
- 市場：美國、台灣

## 重要限制
本版 RSS 搜尋器是可執行的「近期資料蒐集 MVP」，不是完整的 2023–2026 歷史資料庫。Google News RSS、Yahoo RSS 等來源不保證提供完整歷史搜尋結果。歷史回補必須逐一確認資料供應商的日期涵蓋、授權、時區與歷史版本能力後再接入。尤其經濟日曆的 forecast/previous/revision 必須保留當時可見版本（point-in-time）；FRED 的事後修訂序列不能直接取代當時市場預期。

## 安裝
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## 執行
```bash
python main.py --mode sample
```
預設輸出到 `data/raw/`。可用 `--days 7` 調整近期搜尋天數。

## 輸出欄位
`news_id, market, category, title, published_at, published_at_tz, source, url, query, collected_at, content_type`

## 下一階段
1. 驗證 RSS 實際回傳的日期範圍與重複率。
2. 加入有授權且支援歷史日期查詢的新聞資料供應商。
3. 加入美國／台灣官方經濟日曆來源及 PIT 欄位。
4. 加入斷點續跑、錯誤紀錄、品質檢查與人工標註匯出。
