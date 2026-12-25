# Research data pipeline v1 rebuild

## Goal

Replace the previous mixed prototype with a reproducible, source-first collection system for the thesis. The old branches remain untouched; this branch is the clean rebuild track.

## Ownership boundary

- Researcher supplies 006208 prices, financing/margin data, Taiwan market index OHLC, institutional flows and market turnover from TEJ.
- This pipeline collects Taiwan market news (A track), narrowly scoped US macro/policy news (B track), official event calendars/releases, Taiwan market-policy notices, and metadata needed to audit the news sample.
- Do not collect 006208 security-level data here.

## Research window

- Historical backfill starts: 2023-01-01.
- Continue daily incremental collection after backfill.
- 2023-2025 are training/development; 2026 is out-of-sample. Never use 2026 to tune prompts, filters, features or models.
- Store source timestamps as published; also store UTC and Asia/Taipei conversions. Never fabricate historical `available_at`. Store actual collection time as `collected_at`; set `available_at` only when the source provides defensible evidence.

## Inclusion rules

### A track: Taiwan equity-market news only

Include items directly about Taiwan listed/OTC equity markets, TAIEX/OTC market movements, Taiwan-market institutional flows, Taiwan equity-market regulation, trading mechanisms, and official market announcements.

Exclude generic global markets, bonds, FX, oil, broad risk appetite, and stories that merely speculate about indirect transmission to Taiwan. A single-company story is excluded unless it has a clear market-wide or index-level relevance.

### B track: specified US macro/policy only

Include Fed/FOMC policy and rate decisions, US CPI, PCE, GDP and employment/labor releases, and news directly reporting those specified events or policy decisions.

Exclude generic international financial-market coverage, unrelated yields/FX/commodities, and broad global sentiment unless explicitly tied to one of the defined B-track variables.

## Architecture

1. **Source adapters**: one adapter per source/API/RSS/feed. Each adapter documents terms, historical limits, rate limits, pagination and timestamp semantics.
2. **Immutable raw layer**: save original response bytes/JSON/XML, retrieval URL/query, HTTP status, retrieval time, response hash and adapter version. Never overwrite raw responses.
3. **Normalization layer**: map source-specific records to a common schema while retaining original fields.
4. **Eligibility layer**: apply explicit A/B scope rules. Keep rejected records and a reason code; do not silently discard.
5. **Deduplication layer**: exact URL/ID first, then normalized title and similarity within a bounded time window. Preserve cluster membership and canonical record.
6. **Quality layer**: validate timestamps, required fields, date coverage, source counts, duplicate rates, failed windows, and unexpected volume changes.
7. **Enrichment layer**: optional sentiment classification only after raw collection and eligibility. Record model/provider/version, prompt/version, run time and output. Never overwrite source data.
8. **Daily feature layer**: aggregate only information available by the defined prediction cutoff; preserve publication and collection times to prevent look-ahead bias.
9. **Automation**: GitHub Actions runs incremental collection, tests and reports. Historical backfill is a separate manually dispatched workflow with checkpoints and bounded concurrency.
10. **Storage**: do not commit large raw datasets or credentials to the source repository. Persist data to the configured external backup/storage destination; GitHub Actions artifacts are diagnostic/temporary, not the sole long-term database.

## Canonical news fields

- `record_id`, `source_id`, `source_name`, `market_track` (A/B), `category`
- `title`, `summary`, `article_url`, `source_published_raw`
- `published_at_source`, `published_at_utc`, `published_at_taipei`
- `collected_at_utc`, `available_at` (nullable; evidence required)
- `raw_response_path`, `raw_response_sha256`, `adapter_version`
- `eligibility_status`, `eligibility_reason`, `duplicate_cluster_id`
- sentiment fields kept in a separate enrichment table/file

## Completion criteria

The backfill is not called complete until a machine-generated report shows, by source and month:
- attempted windows, successful windows, failed windows and zero-result windows;
- record counts before and after eligibility and deduplication;
- timestamp missing/unknown rates;
- raw-response hashes and file counts;
- source-specific historical coverage limits;
- retry/error details and reproducible test results.

A search engine returning zero results is never evidence that no news existed. Search-index discovery may supplement but cannot be described as a complete archive.

## Daily report versus research crawler

The daily ChatGPT brief is a web-search-and-analysis workflow, not this repository's crawler. It is useful for current situational awareness but is not a deterministic historical data source and must not be copied as the thesis data-collection method.

## Safety and research integrity

- No paywall bypass, login scraping, CAPTCHA bypass, or evasion of rate limits.
- Respect official API/feed terms and source robots/access policies.
- Keep secrets in GitHub Actions Secrets; never commit tokens or credentials.
- Do not claim full historical coverage unless the coverage audit demonstrates it.
- Keep raw source content and derived sentiment separate.
