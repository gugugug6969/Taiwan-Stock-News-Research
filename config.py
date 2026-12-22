from dataclasses import dataclass

@dataclass(frozen=True)
class FeedQuery:
    market: str
    category: str
    query: str

# 先採窄而明確的查詢，避免蒐集大量與台股無關的單一公司新聞。
FEED_QUERIES = [
    FeedQuery("US", "macro_rate", '"Federal Reserve" OR Fed OR FOMC interest rates inflation jobs GDP'),
    FeedQuery("US", "macro_rate", 'US CPI inflation Treasury yields Federal Reserve rate decision'),
    FeedQuery("TW", "taiwan_market", '台股 OR 加權指數 OR 台灣股市 OR 台股盤勢'),
    FeedQuery("TW", "institutional_flow", '外資買賣超 OR 三大法人 OR 台股資金'),
]

GOOGLE_NEWS_RSS = "https://news.google.com/rss/search"
OUTPUT_DIR = "data/raw"
USER_AGENT = "TaiwanStockNewsResearch/0.1 (academic research; contact: configure-your-email)"
