from dataclasses import dataclass


@dataclass(frozen=True)
class FeedQuery:
    query_id: str
    market: str
    category: str
    query: str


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
        "TW_MARKET", "TW", "taiwan_market",
        '台股 OR 加權指數 OR 台灣股市 OR 台股盤勢',
    ),
    FeedQuery(
        "TW_INSTITUTIONAL", "TW", "institutional_flow",
        '外資買賣超 OR 三大法人 OR 投信買超 OR 台股資金',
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
