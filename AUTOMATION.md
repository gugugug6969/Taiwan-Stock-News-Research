# 市場資料雲端更新

GitHub Actions workflow：`.github/workflows/download-market-data.yml`

- 使用 GitHub-hosted runner 執行，不占用 Codespaces。
- 下載 006208、加權指數及 006208 融資融券歷史資料。
- 匯入 SQLite，計算五組市場特徵，輸出中英文欄位 CSV。
- 執行測試後，將原始 CSV 與特徵 CSV 提交回 `research-v1-rebuild`。
- 006208 技術指標使用還原收盤價；缺漏或除權息調整因子不連續時停止，不混算。
- 台灣 VIX 在完成官方逐日稽核前仍標示 candidate_unverified。

手動執行：GitHub → Actions → Download and build 006208 market data → Run workflow。
