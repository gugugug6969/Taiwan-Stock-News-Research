# Data source limitations and research safeguards

## News
- Google News RSS date operators can discover candidate articles in date windows.
- Search-result availability is not a complete archive. Missing results must not be interpreted as zero news.
- Store source URL, title, published timestamp, collection timestamp, query, and coverage status.
- Do not scrape full article bodies unless the source's terms and access rights permit it.
- For a thesis-grade historical corpus, validate every source's date coverage and licensing; preserve raw responses and retrieval logs.

## Economic calendar
- Trading Economics documents historical calendar endpoints and fields such as Actual, Previous, Forecast, TEForecast, LastUpdate and Revised.
- Historical calendar output alone does not prove that Forecast/Previous are the exact values visible to market participants before the release. The project labels records as PIT-unverified by default.
- Before using forecast surprise as a model feature, obtain and test the provider's Point-in-Time entitlement/semantics. Save a vintage/as-of timestamp and the exact raw response.
- Keep event timestamps in provider timezone/UTC metadata and convert to Asia/Taipei only in a separate derived field.

## No look-ahead
- A feature is usable only after its public release time plus the chosen processing/availability lag.
- 2026 is the out-of-sample period. Do not train, tune thresholds, select features, or revise sentiment rules using 2026 labels.
- Do not use later revisions of macroeconomic data as if they were known at the original release.
