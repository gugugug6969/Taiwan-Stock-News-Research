# 006208 市場特徵研究資料庫

本專案目前只保留 006208 市場資料研究流程，不再執行舊版新聞爬蟲、RSS 蒐集或財經日曆蒐集。

## 五組市場特徵

| 群組 | 資料來源 | 特徵 |
|---|---|---|
| 市場恐慌 Market Fear | 台灣 VIX | 原始值、252日歷史百分位、5日變化率 |
| 技術面 Technical | 006208 | RSI(6)、RSI(14)、布林 %B、布林 Bandwidth |
| 籌碼面 Positioning | 006208 | 融資餘額變化率、融券餘額變化率、融資增減減融券增減 |
| 大盤環境 Market Regime | 加權指數 TAIEX | 5日報酬率、20日報酬率、20日波動率 |
| 成交量 Trading Activity | 006208 | 5/20日均量比、20/60日均量比、5日成交量變化率 |

欄位中文／英文對照見 [市場特徵字典](docs/MARKET_FEATURES_DICTIONARY_ZH.md)。

## 資料來源及除權息

- 006208 原始 OHLCV：TWSE 個股日成交資訊。
- 006208 還原收盤價 Adjusted Close：Yahoo Finance chart data；只用於價格技術指標，與原始收盤價分欄保存。
- 加權指數：TWSE 每日收盤行情。
- 006208 融資融券：TWSE MI_MARGN。
- 台灣 VIX：既有 CSV 為第三方歷史整理，狀態仍為 candidate_unverified，完成官方逐日核對前不得標示為官方驗證資料。
- 除權息／分割事件另存，價格技術指標不混用還原價與未還原價；缺少還原價時程式會停止。

## GitHub Actions 雲端下載

下載 workflow：`.github/workflows/download-market-data.yml`；資料庫持久化 workflow：`.github/workflows/persist-market-db.yml`

在 GitHub → Actions → **Download and build 006208 market data** → Run workflow，可在雲端重新下載並建置。Workflow 也會在下載程式或 workflow 修改後自動執行。

成功後會提交：
- `data/market/006208_prices_raw.csv`
- `data/market/taiex_daily.csv`
- `data/market/006208_margin_short.csv`
- `data/market/research_features_daily_zh_en.csv`

資料庫為 `data/research.sqlite3`。市場資料下載完成後，第二個 GitHub Actions workflow 會重新建置、測試並將 SQLite 資料庫提交回分支；資料表結構在 `database/schema.sql`。

## 手動執行

```bash
python scripts/download_market_data.py
python src/import_market_data.py
python src/import_research_market_data.py --prices data/market/006208_prices_raw.csv --taiex data/market/taiex_daily.csv --margin-short data/market/006208_margin_short.csv
python src/build_vix_features.py
python src/build_research_features.py
python scripts/export_market_features.py
python -m pytest -q
```
