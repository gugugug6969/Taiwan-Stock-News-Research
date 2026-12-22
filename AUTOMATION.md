# 自動化研究資料更新

## 每日排程

GitHub Actions workflow：`.github/workflows/daily-research-update.yml`

- 每日約台灣時間 07:20 執行（GitHub cron 以 UTC 設定，實際啟動可能延遲）。
- 也可以在 GitHub Actions 頁面手動執行 `Daily research data update`。
- 每次先從 Google Drive 下載最新備份並驗證 ZIP，再還原資料。
- 新聞只抓最近 7 天，使用既有新聞 ID 去重；Google News RSS 的歷史涵蓋仍屬未驗證，不宣稱完整。
- 更新當年度美國／台灣官方財經日曆。
- 最後建立 SHA-256 manifest 備份並上傳 Google Drive。
- 使用 GitHub Actions 的暫存執行環境，不會持續占用 Codespaces。

## 第一次啟用前必做

在 Repository → Settings → Secrets and variables → Actions → New repository secret 建立：

1. `GDRIVE_REMOTE`：填入已設定的 rclone remote 名稱，例如 `gdrive:`。
2. `RCLONE_CONFIG_B64`：將 Codespaces 中 `.secrets/rclone.conf` 的**完整檔案內容**做 Base64 編碼後貼入。不要把原始設定檔或 OAuth client secret 貼到聊天、Issue 或程式碼。

在 Codespaces 產生 Base64 字串的指令：

```bash
base64 -w 0 .secrets/rclone.conf
```

只將終端機輸出貼到 GitHub Secret `RCLONE_CONFIG_B64`。不要把輸出貼回聊天，也不要 commit `.secrets/`。

若不想把 Google Drive 授權交給 GitHub Actions，就不要建立這兩個 secrets；workflow 會在驗證階段停止，不會啟動資料蒐集。

## 研究設計保護

- 每日自動更新只補近期新聞；新增 query_id 的完整歷史回補仍應在 Codespaces 以可監控方式執行。
- 2026 年仍是樣本外資料，不得用來調整 Prompt、情緒規則、特徵或模型。
- ChatGPT 網頁版情緒標註不會被此 workflow 自動化。它不是 API；仍需人工上傳批次、保存原始回覆，再用 Python 匯入及驗證。
- 006208 行情由研究者自行取得，不在本爬蟲中蒐集。
- 備份包含 raw、source_responses、state、logs 及 sentiment；不包含 secrets 或備份 ZIP 本身。
- workflow 不執行 CNYES 全歷史回補，避免每日排程重複執行長任務。
