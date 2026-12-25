PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS collection_runs (
 run_id TEXT PRIMARY KEY, run_type TEXT NOT NULL CHECK(run_type IN ('historical_backfill','daily_incremental','manual_review')),
 started_at_utc TEXT NOT NULL, finished_at_utc TEXT,
 status TEXT NOT NULL CHECK(status IN ('running','completed','partial','failed')), notes TEXT
);
CREATE TABLE IF NOT EXISTS sources (
 source_id TEXT PRIMARY KEY, source_name TEXT NOT NULL,
 market_track TEXT NOT NULL CHECK(market_track IN ('A','B')),
 source_type TEXT NOT NULL, base_url TEXT NOT NULL,
 enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
 timestamp_policy TEXT, notes TEXT
);
CREATE TABLE IF NOT EXISTS news_items (
 record_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(source_id),
 source_item_id TEXT, market_track TEXT NOT NULL CHECK(market_track IN ('A','B')),
 title TEXT NOT NULL, summary TEXT, article_url TEXT NOT NULL,
 source_published_raw TEXT, published_at_source TEXT, published_at_utc TEXT,
 published_at_taipei TEXT, available_at_utc TEXT, collected_at_utc TEXT NOT NULL,
 collection_run_id TEXT REFERENCES collection_runs(run_id), raw_response_path TEXT,
 raw_response_sha256 TEXT, adapter_version TEXT,
 eligibility_status TEXT NOT NULL DEFAULT 'pending' CHECK(eligibility_status IN ('pending','eligible','excluded','needs_review')),
 eligibility_reason TEXT, duplicate_cluster_id TEXT, canonical_record_id TEXT REFERENCES news_items(record_id),
 timestamp_quality TEXT NOT NULL DEFAULT 'unknown' CHECK(timestamp_quality IN ('verified','date_only','unknown','conflicting')),
 created_at_utc TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(source_id,source_item_id), UNIQUE(source_id,article_url)
);
CREATE INDEX IF NOT EXISTS idx_news_published_taipei ON news_items(published_at_taipei);
CREATE INDEX IF NOT EXISTS idx_news_track_time ON news_items(market_track,published_at_taipei);
CREATE INDEX IF NOT EXISTS idx_news_eligibility ON news_items(eligibility_status);
CREATE TABLE IF NOT EXISTS sentiment_annotations (
 annotation_id TEXT PRIMARY KEY, record_id TEXT NOT NULL REFERENCES news_items(record_id),
 sentiment_label TEXT NOT NULL CHECK(sentiment_label IN ('多','中偏多','中','中偏空','空')),
 sentiment_score REAL NOT NULL CHECK(sentiment_score IN (-1.0,-0.5,0.0,0.5,1.0)),
 rationale TEXT NOT NULL, analyst_type TEXT NOT NULL, analyst_version TEXT NOT NULL,
 prompt_version TEXT NOT NULL, input_sha256 TEXT NOT NULL, analyzed_at_utc TEXT NOT NULL,
 is_current INTEGER NOT NULL DEFAULT 1 CHECK(is_current IN (0,1))
);
CREATE INDEX IF NOT EXISTS idx_sentiment_record ON sentiment_annotations(record_id,is_current);
CREATE TABLE IF NOT EXISTS daily_track_summaries (
 trade_date TEXT NOT NULL, market_track TEXT NOT NULL CHECK(market_track IN ('A','B')),
 window_start_taipei TEXT NOT NULL, window_end_taipei TEXT NOT NULL,
 eligible_news_count INTEGER NOT NULL, bullish_count INTEGER NOT NULL,
 slightly_bullish_count INTEGER NOT NULL, neutral_count INTEGER NOT NULL,
 slightly_bearish_count INTEGER NOT NULL, bearish_count INTEGER NOT NULL,
 sentiment_sum REAL, sentiment_mean REAL,
 summary_status TEXT NOT NULL CHECK(summary_status IN ('has_news','no_eligible_news','incomplete')),
 generated_at_utc TEXT NOT NULL, PRIMARY KEY(trade_date,market_track)
);
CREATE TABLE IF NOT EXISTS source_coverage (
 coverage_id TEXT PRIMARY KEY, source_id TEXT NOT NULL REFERENCES sources(source_id),
 window_start_taipei TEXT NOT NULL, window_end_taipei TEXT NOT NULL,
 attempted_at_utc TEXT NOT NULL,
 status TEXT NOT NULL CHECK(status IN ('success','zero_results','failed','blocked','not_available')),
 records_found INTEGER NOT NULL DEFAULT 0, error_detail TEXT, response_sha256 TEXT
);
-- No-news is summary_status=no_eligible_news with NULL scores, never neutral 0.

-- Market index observations are stored separately from news and sentiment.
CREATE TABLE IF NOT EXISTS market_index_daily (
 index_code TEXT NOT NULL,
 trade_date TEXT NOT NULL,
 close_value REAL NOT NULL,
 source_name TEXT NOT NULL,
 source_url TEXT NOT NULL,
 source_file_sha TEXT,
 verification_status TEXT NOT NULL DEFAULT 'candidate_unverified'
   CHECK(verification_status IN ('candidate_unverified','verified_official')),
 collected_at_utc TEXT NOT NULL,
 PRIMARY KEY(index_code,trade_date)
);
CREATE INDEX IF NOT EXISTS idx_market_index_date ON market_index_daily(index_code,trade_date);

CREATE TABLE IF NOT EXISTS market_index_features (
 index_code TEXT NOT NULL,
 trade_date TEXT NOT NULL,
 rsi_6 REAL, rsi_14 REAL,
 sma_5 REAL, sma_20 REAL, sma_60 REAL,
 bb20_middle REAL, bb20_upper REAL, bb20_lower REAL,
 bb20_percent_b REAL, bb20_bandwidth REAL,
 change_1d REAL, change_5d REAL, change_20d REAL,
 zscore_20 REAL, zscore_60 REAL,
 percentile_252 REAL,
 PRIMARY KEY(index_code,trade_date),
 FOREIGN KEY(index_code,trade_date) REFERENCES market_index_daily(index_code,trade_date)
);
CREATE INDEX IF NOT EXISTS idx_market_features_date ON market_index_features(index_code,trade_date);


-- Daily raw observations for the 006208 research target and TAIEX market context.
-- Keep source values separate from derived features.
CREATE TABLE IF NOT EXISTS etf_daily_prices (
  symbol TEXT NOT NULL,
  trade_date TEXT NOT NULL,
  open REAL, high REAL, low REAL, close REAL NOT NULL,
  volume REAL NOT NULL,
  adjusted_close REAL,
  source_name TEXT NOT NULL,
  source_url TEXT,
  source_file_sha TEXT,
  available_at_taipei TEXT,
  collected_at_utc TEXT NOT NULL,
  PRIMARY KEY(symbol, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_etf_prices_date ON etf_daily_prices(symbol, trade_date);

CREATE TABLE IF NOT EXISTS taiex_daily (
  trade_date TEXT PRIMARY KEY,
  close REAL NOT NULL,
  source_name TEXT NOT NULL,
  source_url TEXT,
  source_file_sha TEXT,
  available_at_taipei TEXT,
  collected_at_utc TEXT NOT NULL
);

-- Daily margin/short-sale balances for the ETF.
CREATE TABLE IF NOT EXISTS etf_margin_short_daily (
  symbol TEXT NOT NULL,
  trade_date TEXT NOT NULL,
  margin_balance REAL,
  margin_change REAL,
  short_balance REAL,
  short_change REAL,
  source_name TEXT NOT NULL,
  source_url TEXT,
  source_file_sha TEXT,
  available_at_taipei TEXT,
  collected_at_utc TEXT NOT NULL,
  PRIMARY KEY(symbol, trade_date)
);
CREATE INDEX IF NOT EXISTS idx_etf_margin_short_date ON etf_margin_short_daily(symbol, trade_date);

-- One row per trade date; selected feature set for the five research groups.
CREATE TABLE IF NOT EXISTS research_features_daily (
  trade_date TEXT PRIMARY KEY,
  vix_close REAL,
  vix_percentile_252 REAL,
  vix_change_5d_pct REAL,
  etf_rsi_6 REAL,
  etf_rsi_14 REAL,
  etf_bb_percent_b REAL,
  etf_bb_bandwidth REAL,
  margin_balance_change_pct REAL,
  short_balance_change_pct REAL,
  margin_short_net_change REAL,
  taiex_return_5d_pct REAL,
  taiex_return_20d_pct REAL,
  taiex_volatility_20d REAL,
  etf_volume_ratio_5d REAL,
  etf_volume_ratio_20d REAL,
  etf_volume_change_5d_pct REAL,
  feature_version TEXT NOT NULL,
  calculated_at_utc TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_research_features_date ON research_features_daily(trade_date);

-- Forward returns are outcomes, not input features. Keep them in a separate table.
CREATE TABLE IF NOT EXISTS etf_forward_targets (
  symbol TEXT NOT NULL,
  trade_date TEXT NOT NULL,
  horizon_days INTEGER NOT NULL CHECK(horizon_days IN (5,10,20,40)),
  future_return_pct REAL,
  direction INTEGER CHECK(direction IN (-1,0,1)),
  target_available_date TEXT,
  PRIMARY KEY(symbol, trade_date, horizon_days)
);
CREATE INDEX IF NOT EXISTS idx_forward_targets_horizon ON etf_forward_targets(symbol,horizon_days,trade_date);


-- Chinese-readable view for the selected five feature groups.
CREATE VIEW IF NOT EXISTS research_features_daily_zh AS
SELECT
 trade_date AS "交易日期 Trade Date",
 vix_close AS "台灣VIX收盤值 TAIWAN VIX Close",
 vix_percentile_252 AS "VIX歷史百分位252日 VIX Percentile 252D",
 vix_change_5d_pct AS "VIX五日變化率 VIX Change 5D %",
 etf_rsi_6 AS "006208相對強弱指標6日 RSI 6",
 etf_rsi_14 AS "006208相對強弱指標14日 RSI 14",
 etf_bb_percent_b AS "006208布林通道位置 Bollinger %B",
 etf_bb_bandwidth AS "006208布林通道寬度 Bollinger Bandwidth",
 margin_balance_change_pct AS "融資餘額變化率 Margin Balance Change %",
 short_balance_change_pct AS "融券餘額變化率 Short Balance Change %",
 margin_short_net_change AS "融資增減減融券增減 Margin Change - Short Change",
 taiex_return_5d_pct AS "加權指數五日報酬率 TAIEX Return 5D %",
 taiex_return_20d_pct AS "加權指數二十日報酬率 TAIEX Return 20D %",
 taiex_volatility_20d AS "加權指數二十日波動率 TAIEX Volatility 20D",
 etf_volume_ratio_5d AS "006208五日二十日均量比 Volume Ratio 5D/20D",
 etf_volume_ratio_20d AS "006208二十日六十日均量比 Volume Ratio 20D/60D",
 etf_volume_change_5d_pct AS "006208成交量五日變化率 Volume Change 5D %",
 feature_version AS "特徵版本 Feature Version",
 calculated_at_utc AS "計算時間 UTC"
FROM research_features_daily;

-- Corporate actions are retained as a separate auditable raw layer.
-- Adjusted prices are imported from a documented provider; this table does not
-- silently reconstruct adjusted prices from incomplete event data.
CREATE TABLE IF NOT EXISTS etf_corporate_actions (
  symbol TEXT NOT NULL,
  action_date TEXT NOT NULL,
  action_type TEXT NOT NULL CHECK(action_type IN ('除息','除權','除權息','分割','反分割','減資','其他')),
  previous_close REAL,
  reference_price REAL,
  cash_dividend_per_share REAL,
  stock_dividend_ratio REAL,
  capital_reduction_ratio REAL,
  source_name TEXT NOT NULL,
  source_url TEXT,
  source_file_sha TEXT,
  collected_at_utc TEXT NOT NULL,
  PRIMARY KEY(symbol,action_date,action_type)
);
CREATE INDEX IF NOT EXISTS idx_etf_corporate_actions_date
  ON etf_corporate_actions(symbol,action_date);
