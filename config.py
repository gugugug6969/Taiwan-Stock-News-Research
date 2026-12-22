from dataclasses import dataclass


@dataclass(frozen=True)
class FeedQuery:
    query_id: str
    market: str
    category: str
    query: str


# Keep queries focused on market-wide information. A new query_id intentionally
# creates a separate historical collection stream; the runner will backfill it.
FEED_QUERIES = [
    FeedQuery(
        "US_MONETARY_POLICY", "US", "monetary_policy",
        '"Federal Reserve" OR Fed OR FOMC OR interest rate OR monetary policy',
    ),
    FeedQuery(
        "US_INFLATION", "US", "inflation",
        '"US CPI" OR "US inflation" OR PCE OR "consumer prices"',
    ),
    FeedQuery(
        "US_LABOR", "US", "labor",
        '"US jobs report" OR payrolls OR unemployment OR "labor market"',
    ),
    FeedQuery(
        "US_MACRO", "US", "macro",
        '"US GDP" OR "US economy" OR recession OR "economic growth"',
    ),
    FeedQuery(
        "US_TREASURY_TRADE", "US", "treasury_trade_policy",
        '"US Treasury yield" OR "Treasury yields" OR tariffs OR trade policy OR dollar index',
    ),
    FeedQuery(
        "TW_MARKET", "TW", "taiwan_market",
        '台股 OR 加權指數 OR 台灣股市 OR 台股盤勢',
    ),
    FeedQuery(
        "TW_INSTITUTIONAL", "TW", "institutional_flow",
        '外資買賣超 OR 三大法人 OR 投信買超 OR 台股資金',
    ),
    FeedQuery(
        "TW_MONETARY_POLICY", "TW", "monetary_policy",
        '台灣央行 OR 中央銀行 OR 理監事會議 OR 重貼現率 OR 利率政策 OR 貨幣政策',
    ),
    FeedQuery(
        "TW_INFLATION", "TW", "inflation",
        '台灣 CPI OR 消費者物價指數 OR 台灣通膨 OR 物價上漲 OR 主計總處物價',
    ),
    FeedQuery(
        "TW_MACRO_GROWTH", "TW", "macro_growth",
        '台灣 GDP OR 經濟成長率 OR 景氣對策信號 OR 景氣燈號 OR 主計總處經濟',
    ),
    FeedQuery(
        "TW_EXPORT_TRADE", "TW", "export_trade",
        '台灣出口 OR 外銷訂單 OR 出口訂單 OR 貿易統計 OR 出口成長',
    ),
    FeedQuery(
        "TW_FX", "TW", "foreign_exchange",
        '新台幣匯率 OR 台幣升值 OR 台幣貶值 OR 外資匯入 OR 外資匯出',
    ),
]

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"

DATA_DIR = "data"
OUTPUT_DIR = f"{DATA_DIR}/raw"
SOURCE_RESPONSE_DIR = f"{DATA_DIR}/source_responses"
STATE_DIR = f"{DATA_DIR}/state"
LOG_DIR = f"{DATA_DIR}/logs"

USER_AGENT = (
    "TaiwanStockNewsResearch/0.3 "
    "(academic research; contact: configure-your-email)"
)

TIMEZONE_TAIPEI = "Asia/Taipei"
