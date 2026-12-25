# Taiwan VIX historical data

- Index: TAIWAN VIX / 臺指選擇權波動率指數（not US VIX）
- Series code in this project: `TAIWAN_VIX`
- Date range in this snapshot: 2023-01-03 to 2026-12-24
- Rows: 961; yearly counts: 2023=239, 2024=242, 2025=243, 2026=237
- Source file: https://github.com/wenchiehlee-money/VIX/blob/main/taiwan_vix_historical.csv
- Source type: third-party/community compilation; not an official exchange download.
- Original source column: `IVIXTWN`; mapped to `close_value`.
- Status: `candidate_unverified`. Do not use as final thesis data until checked against TAIFEX records.
- No duplicate dates were found in this snapshot. Row counts alone do not establish complete trading-day coverage.
- Missing values are not forward-filled. Missing trading dates must remain missing until checked.
- The data is stored separately from news and sentiment annotations.

## Import

Run from the repository root:

```bash
python src/import_market_data.py --csv data/market/taiwan_vix_daily.csv
```

The importer creates/uses `data/research.sqlite3` and writes to `market_index_daily`.
