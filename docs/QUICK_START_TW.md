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
