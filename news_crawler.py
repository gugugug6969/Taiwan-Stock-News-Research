import hashlib
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode

import feedparser
import requests

from config import GOOGLE_NEWS_RSS, USER_AGENT, FeedQuery

def _stable_id(market: str, title: str, url: str) -> str:
    raw = f"{market}|{title.strip()}|{url.strip()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]

def fetch_google_news(query: FeedQuery, days: int = 7, pause: float = 1.0) -> list[dict]:
    """Fetch recent Google News RSS results. This does NOT guarantee historical completeness."""
    params = {"q": f"{query.query} when:{days}d", "hl": "zh-TW" if query.market == "TW" else "en-US",
              "gl": "TW" if query.market == "TW" else "US",
              "ceid": "TW:zh-Hant" if query.market == "TW" else "US:en"}
    url = f"{GOOGLE_NEWS_RSS}?{urlencode(params)}"
    headers = {"User-Agent": USER_AGENT}
    response = requests.get(url, headers=headers, timeout=30)
    response.raise_for_status()
    parsed = feedparser.parse(response.content)
    collected = datetime.now(timezone.utc).isoformat()
    rows = []
    cutoff = datetime.now(timezone.utc) - timedelta(days=days + 1)
    for entry in parsed.entries:
        published = None
        if getattr(entry, "published_parsed", None):
            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
        if published and published < cutoff:
            continue
        title = (getattr(entry, "title", "") or "").strip()
        link = (getattr(entry, "link", "") or "").strip()
        if not title or not link:
            continue
        source = ""
        if getattr(entry, "source", None):
            source = entry.source.get("title", "") or ""
        rows.append({
            "news_id": _stable_id(query.market, title, link),
            "market": query.market,
            "category": query.category,
            "title": title,
            "published_at": published.isoformat() if published else "",
            "published_at_tz": "UTC",
            "source": source,
            "url": link,
            "query": query.query,
            "collected_at": collected,
            "content_type": "rss_metadata",
        })
    time.sleep(pause)
    return rows
