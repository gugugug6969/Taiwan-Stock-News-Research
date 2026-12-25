# Taiwan VIX data and derived features

The series is TAIFEX TAIWAN VIX (TXO-implied expected 30-day volatility), not US VIX.
Candidate snapshot: 2023-01-03 to 2026-12-24, 961 rows, source column IVIXTWN.
Community CSV source: https://github.com/wenchiehlee-money/VIX/blob/main/taiwan_vix_historical.csv
Current status remains candidate_unverified. Do not silently promote it to official-verified.

## Derived features
- RSI(6), RSI(14): Wilder smoothing on VIX level; high RSI means VIX has risen strongly, not that the stock is overbought.
- SMA(5/20/60).
- Bollinger(20, 2): middle/upper/lower, %B, bandwidth.
- VIX changes over 1/5/20 trading days.
- Rolling z-score(20/60) and 252-day empirical percentile.
- Rolling features use only current and prior observations; early warm-up periods stay NULL.

## Commands
```bash
python src/import_market_data.py
python src/build_vix_features.py
python src/audit_taiwan_vix.py --start 2023-01-01 --end 2026-12-24
```

The audit compares the community series with the TAIFEX index-zone endpoint. That endpoint has been observed to repeat a stale prior-day value on some dates. Therefore differences and repeated values require review against official monthly/daily files; the script never marks data verified automatically. TAIFEX E-Data Shop also lists a paid monthly historical TAIWAN VIX product starting 2007-01.
