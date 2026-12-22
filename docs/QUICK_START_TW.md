# 使用說明（Windows / Google Colab）

## 需要準備
1. GitHub 帳號（你已經有）。
2. Python 3.10 或更新版本；建議 Python 3.11。
3. 網路連線。
4. 若要抓 Trading Economics 日曆，需有可用 API Key；沒有 Key 仍可先測新聞 RSS。
5. 儲存空間：CSV 會隨蒐集量增加，建議先在本機或 Google Drive 建立資料夾。

## Windows 本機執行
在 GitHub 專案頁按 Code -> Download ZIP，解壓縮後於資料夾空白處開啟 PowerShell：

```powershell
py -3.11 -m venv .venv
.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m unittest discover -s tests -v
```

近期 RSS 小測試：
```powershell
python main.py --mode sample --days 7
```

歷史候選新聞測試（先跑一個月，不要直接跑四年）：
```powershell
python historical_news_run.py --start 2023-01-01 --end 2023-01-31 --window-days 7
```

若要正式回補，再逐步把 end 日期延長。中斷後使用相同命令重跑，程式會讀取 state 檔跳過已完成區間。若你改了搜尋關鍵字或市場分類，請先備份並重設 state，避免舊進度誤跳過新任務。

## Trading Economics 日曆
先在 PowerShell 設定環境變數（只在目前視窗有效）：
```powershell
$env:TE_API_KEY="貼上你自己的 API Key"
python economic_calendar_run.py --start 2023-01-01 --end 2023-01-31
```
不要把真正的 API Key 貼到 GitHub、程式碼、截圖或公開對話。 .env.example 只是格式範本，不要填真實金鑰後提交。


## GitHub Codespaces（主要執行環境）

1. 開啟專案的 `crawler-v0.2` 分支：  
   https://github.com/gugugug6969/Taiwan-Stock-News-Research/tree/crawler-v0.2
2. 點選綠色 **Code** -> **Codespaces** -> **Create codespace on crawler-v0.2**。
3. 第一次建立時會依照 `.devcontainer/devcontainer.json` 使用 Python 3.11，並自動安裝 `requirements.txt`。
4. Codespaces 開啟後，在 Terminal 執行：
   ```bash
   python -m unittest discover -s tests -v
   python main.py --mode sample --days 7
   ```
5. 歷史新聞先只測一個月：
   ```bash
   python historical_news_run.py --start 2023-01-01 --end 2023-01-31 --window-days 7
   ```

### Codespaces 資料保存注意事項
- `data/` 已列入 `.gitignore`，新聞 CSV、進度檔及錯誤紀錄不會被誤提交到公開 Repository。
- 停止 Codespace 與刪除 Codespace 不同；停止後工作區通常仍保留，但刪除 Codespace 會失去其中未另行備份的資料。
- **不要把 Codespaces 工作區當成唯一的研究資料備份。** 正式長時間蒐集前，必須先設定外部備份目的地並測試還原。
- Codespaces 的免費使用額度以 core-hours 計算，實際可執行時數會依選用的核心數而變動；請在 GitHub Billing 檢查當月剩餘額度。
- 不要將 API Key 寫進程式碼或提交到 Git。需要 Trading Economics 時，請使用 Codespaces 的環境變數／Secret 設定 `TE_API_KEY`。

目前歷史新聞搜尋仍是候選發現機制，並非完整歷史新聞資料庫；請先檢查資料品質與涵蓋率，再決定是否作為論文樣本。

## Google Colab
1. 開啟 Colab，建立新 Notebook。
2. 執行：!git clone -b crawler-v0.2 https://github.com/gugugug6969/Taiwan-Stock-News-Research.git
3. 執行：%cd Taiwan-Stock-News-Research
4. 執行：!pip install -r requirements.txt
5. 先測試：!python -m unittest discover -s tests -v
6. 再跑一個月：!python historical_news_run.py --start 2023-01-01 --end 2023-01-31 --window-days 7

若使用 Colab，執行階段重置會清掉 /content 的暫存檔。正式長時間蒐集前，應將 data 資料夾放到 Google Drive，或定期下載備份；目前此版的 checkpoint 預設在專案資料夾內。

## 目前版本的限制
- Google News RSS 搜尋不是完整歷史新聞資料庫，日期查詢只能取得搜尋引擎當時提供的候選結果。
- RSS 多數只提供標題、時間、來源與連結，不保證有全文。
- Trading Economics 日曆需 API Key；Forecast/Previous 欄位尚未驗證為當時市場可見的 PIT 快照。
- 請先做小樣本，人工核對來源與日期，不能直接把抓到的資料當成論文完整母體。


## 論文資料雙重備份
請依照 [雙重備份與還原手冊](BACKUP_AND_RESTORE_TW.md) 設定 Google Drive（rclone），並使用 `python scripts/backup_data.py` 建立帶 SHA-256 清單的備份 ZIP。最新 ZIP 可從 Codespaces Explorer 下載到自己的電腦。首次 Google Drive 授權需由你本人完成。
