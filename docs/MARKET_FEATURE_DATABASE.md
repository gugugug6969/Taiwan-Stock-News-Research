# 006208 market research database

The database keeps raw market observations separate from derived features and forward outcomes.

## Five feature groups

| Group | Raw source table | Selected fields in `research_features_daily` |
|---|---|---|
| Taiwan VIX | `market_index_daily` (`TAIWAN_VIX`) | close, trailing 252-observation percentile, 5-session change (%) |
| 006208 technical | `etf_daily_prices` | RSI(6), RSI(14), Bollinger(20,2) %B and bandwidth |
| 006208 margin/short | `etf_margin_short_daily` | financing balance change (%), short balance change (%), financing-change minus short-change |
| TAIEX market | `taiex_daily` | 5- and 20-session return (%), 20-session standard deviation of daily returns (%) |
| 006208 volume | `etf_daily_prices` | 5-day average volume / 20-day average volume, 20-day average / 60-day average, 5-session volume change (%) |

## CSV input contracts

All dates must use `YYYY-MM-DD`. Numeric values must be plain numbers (commas are accepted by the importer).

- 006208 prices: `trade_date,open,high,low,close,volume,adjusted_close`
- TAIEX: `trade_date,close`
- 006208 margin/short: `trade_date,margin_balance,margin_change,short_balance,short_change`

Import whichever raw datasets are available:

```bash
python src/import_research_market_data.py --prices data/input/006208_prices.csv --taiex data/input/taiex.csv --margin-short data/input/006208_margin_short.csv
```

Import Taiwan VIX using the existing importer:

```bash
python src/import_market_data.py --csv data/market/taiwan_vix_daily.csv
```

Build the selected feature table:

```bash
python src/build_research_features.py
```

The output is stored in `data/research.sqlite3`, table `research_features_daily`. Missing source observations remain NULL; no forward filling is performed. Initial rolling-window periods remain NULL.

## Forward targets

`etf_forward_targets` stores future 5/10/20/40-session returns and direction separately from predictors. It is intentionally not populated by the feature builder.

## Current data status

The Taiwan VIX candidate CSV is already in the repository but remains `candidate_unverified`. 006208 prices, TAIEX closes, and 006208 margin/short history have table definitions and import contracts; their actual source CSVs have not yet been loaded.
