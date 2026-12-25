# 新聞資料庫與情緒標籤規格

## 正式情緒尺度

| 標籤 | 分數 |
|---|---:|
| 多 | 1.0 |
| 中偏多 | 0.5 |
| 中 | 0.0 |
| 中偏空 | -0.5 |
| 空 | -1.0 |
| 沒有合格新聞 | NaN / SQL NULL |

「中」代表有合格新聞且經分析後判斷中性；「沒有合格新聞」代表該軌該交易日窗口沒有符合條件的新聞。兩者不可互換。資料庫使用 SQL NULL 儲存 NaN 狀態，並以 summary_status=no_eligible_news 明確標記。

## 資料表

- sources：固定來源清單及軌道。
- collection_runs：每次蒐集工作的開始、結束、狀態。
- news_items：原始新聞中繼資料、時間戳、來源、資格與去重欄位。
- sentiment_annotations：獨立保存每次情緒標註、理由、版本與輸入雜湊。
- daily_track_summaries：每個交易日分開保存 A/B 軌統計。
- source_coverage：來源每個查詢窗口成功、零結果、失敗或不可用的紀錄。

## 時間規則

晨報／交易日窗口為前一台股交易日收盤後約 13:30 至當日開盤前 09:00（Asia/Taipei）。週末與休市期間累積到下一交易日。美國發布時間必須換算為台灣時間後再判斷窗口。若來源只提供日期，timestamp_quality=date_only；無法確認時使用 unknown，不得自行補成精確時間。

歷史回溯的 collected_at_utc 填實際回溯蒐集時間；沒有證據時 available_at_utc 留空。禁止把回溯日期偽裝成即時蒐集時間。

## 初始化與測試

在專案根目錄執行：

    python -m unittest discover -s tests -v
    python -c "from src.research_db import connect; c=connect(); print('SQLite schema ready'); c.close()"

資料庫預設建立於 data/research.sqlite3。資料庫檔案與原始新聞資料不應提交到 Git；應定期備份到具持久化與存取控制的儲存位置。
