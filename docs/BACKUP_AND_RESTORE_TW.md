# 論文資料雙重備份（Google Drive＋本機）

## 備份內容
備份程式只封存 `data/raw/`、`data/state/`、`data/logs/`，不會把 API Key、程式碼或 Git 設定放進資料備份。每次產生一個帶 UTC 時間戳記的 ZIP，並附 SHA-256 清單。

## A. 在 Codespaces 設定 Google Drive（一次性）
1. 在 Codespaces Terminal 執行 `mkdir -p .secrets`。\n2. 在 Codespaces Terminal 執行 `rclone config --config .secrets/rclone.conf`。
3. 選擇新增 remote（new remote），名稱輸入 `gdrive`。
4. Storage 選 Google Drive。
5. 使用預設 client ID / client secret 即可；scope 選可建立與管理檔案的完整 Drive 權限（通常是 drive）。
6. 若詢問是否使用自動設定，依 Codespaces 終端機提供的驗證網址在瀏覽器完成 Google 登入與授權。若無法自動開啟，依 rclone 提示使用另一台有瀏覽器的裝置完成授權並貼回驗證碼。
7. 完成後測試：`rclone --config .secrets/rclone.conf lsd gdrive:`。確認能列出 Drive 資料夾。
8. 不要把 rclone.conf、OAuth token 或任何憑證提交到 GitHub。設定檔放在已列入 `.gitignore` 的 `.secrets/` 目錄。刪除 Codespace 前仍須確認外部備份完成。

## B. 設定備份目的地
在 Codespaces Terminal 執行：
```bash
echo 'export GDRIVE_REMOTE="gdrive:"' >> ~/.bashrc
source ~/.bashrc
```
這個設定代表備份會放到 Google Drive 的 `Taiwan-Stock-News-Research/backups` 資料夾。

## C. 執行備份
```bash
python scripts/backup_data.py
```
如果已設定並測試 rclone，程式會建立 ZIP 並上傳 Google Drive；沒有設定時，只會建立本機 ZIP。

## D. 下載到自己的電腦
1. 執行備份程式後，在 VS Code 左側 Explorer 展開 `data/backups/`。
2. 對最新的 `research_data_時間.zip` 按右鍵，選 **Download**（若選單未顯示，可在檔案上按右鍵或使用 Codespaces 檔案下載功能）。
3. 將 ZIP 存在自己的電腦，例如 `論文資料備份/Taiwan-Stock-News-Research/`。
4. 建議每次大量回補完成、每週至少一次，以及修改資料清理規則前備份。

## E. 還原
1. 將 ZIP 上傳到新的 Codespace，或放到專案的 `data/backups/`。
2. 解壓縮 ZIP，將其中的 `data/raw/`、`data/state/`、`data/logs/` 放回專案根目錄。
3. 還原前先把目前的 `data/` 改名留存，避免覆蓋唯一副本。
4. 確認 CSV 可讀、state JSON 可解析，再繼續爬蟲。

## 重要限制
- Google Drive OAuth 初次授權必須由使用者本人完成；本專案不會也不能代替你登入 Google。
- Codespaces 被刪除前，先確認 Google Drive 和本機都各有一份最新 ZIP。
- Google Drive 與本機 ZIP 是備份，不是爬蟲即時同步；每次要定期執行備份程式。
- 歷史新聞 RSS 仍屬候選新聞搜尋，備份不會使其變成完整歷史資料庫。
