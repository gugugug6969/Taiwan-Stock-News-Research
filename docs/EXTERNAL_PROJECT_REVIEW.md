# External project review and integration decisions

Reviewed 2026-12-23. This file records the upstream projects evaluated for the
Taiwan financial-news / US macro-news research pipeline.

## Integrated as an optional dependency

### nk7260ynpa/Tw_stock_crawer
- Upstream: https://github.com/nk7260ynpa/Tw_stock_crawer
- Reviewed commit: daecda9ad8c8cbf36013b3c61bbe20ded6e9e15d
- The project README documents a CNYES date-range query and an empirical
  lookback of about two years. Its CNYES module returns title, timestamp,
  URL, tags and article content, with retry/status handling.
- Integration: `cnyes_news_run.py` reuses its CNYES API client and parser,
  retains each raw JSON page, creates per-day CSV partitions, and checkpoints
  successful dates. The runner clamps its start date to the configured
  lookback window. The existing Google News discovery collector remains the
  fallback/discovery source for earlier dates; it is not a complete archive.
- Install: `pip install -r requirements-external.txt`.
- The upstream project declares MIT in pyproject metadata and its README badge.
  We install the pinned upstream package rather than copying/vendorizing its
  source into this repository.

## Evaluated but not integrated

### TaiwanStat/Taiwan-news-crawlers
- Upstream: https://github.com/TaiwanStat/Taiwan-news-crawlers
- License: MIT.
- Last commit observed: 2018-04-16.
- Its CNA spider crawls current pagination until it passes today's date; it
  does not expose a historical date parameter. Requirements pin Scrapy 1.3.0
  and Twisted 16.6.0. Not suitable as the core 2023-2026 backfill engine.
- It may still be useful as a source-specific parser reference after modern
  site behavior and robots/terms are checked.

### BelNaruto/economic-calendar-python (econcal)
- Upstream: https://github.com/BelNaruto/economic-calendar-python
- License: MIT. It wraps an Apify Actor scraping Investing.com and requires
  APIFY_TOKEN. Its README quotes pay-per-result pricing (~US$10/1,000 events).
- Not integrated because it introduces a paid external service and does not
  establish historical point-in-time vintage availability. The existing
  Trading Economics adapter remains opt-in pending entitlement and PIT review.

### GDELT
- Official data: https://www.gdeltproject.org/data.html
- DOC API: https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/
- DOC article search is a rolling search index (official documentation describes
  recent coverage; it is not a guaranteed complete 2023-2026 archive).
- Raw GDELT event/GKG archives are downloadable historically, but they are
  structured event/knowledge-graph records rather than a complete article
  headline/body corpus. They may support auxiliary event/tone features, but
  must not be mislabeled as the project's news-text sentiment corpus.

## Scope boundary
- 006208 price data is intentionally excluded from this repository's news
  ingestion pipeline; the researcher will provide that dataset separately.
- Keep 2026 as a locked out-of-sample period: no training, tuning, feature
  selection or sentiment-rule calibration using 2026 observations.
- Every provider's coverage and terms must be checked separately. A successful
  request or empty result does not prove archive completeness.
