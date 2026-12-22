"""Date-window Google News RSS search.

Important: date operators are a discovery mechanism, not proof of complete
historical coverage. The output explicitly labels source coverage as unverified.
"""
import hashlib
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode

import feedparser
import requests

from config import GOOGLE_NEWS_RSS, USER_AGENT

def date_windows(start: str, end: str, window_days: int = 7):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last or window_days < 1:
        raise ValueError("Invalid date range/window")
    cursor = first
    while cursor <= last:
        stop = min(cursor + timedelta(days=window_days), last + timedelta(days=1))
        yield cursor, stop
        cursor = stop

def search_window(query: str, market: str, start: date, end_exclusive: date) -> list[dict]:
    after = start.isoformat()
    before = end_exclusive.isoformat()
    q = f"{query} after:{after} before:{before}"
    params = {
        "q": q,
        "hl": "zh-TW" if market == "TW" else "en-US",
        "gl": "TW" if market == "TW" else "US",
        "ceid": "TW:zh-Hant" if market == "TW" else "US:en",
    }
    response = requests.get(
        f"{GOOGLE_NEWS_RSS}?{urlencode(params)}",
        headers={"User-Agent": USER_AGENT}, timeout=40
    )
    response.raise_for_status()
    feed = feedparser.parse(response.content)
    collected = datetime.now(timezone.utc).isoformat()
    output = []
    for entry in feed.entries:
        title = (getattr(entry, "title", "") or "").strip()
        link = (getattr(entry, "link", "") or "").strip()
        if not title or not link:
            continue
        published = ""
        if getattr(entry, "published_parsed", None):
            published = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc).isoformat()
        digest = hashlib.sha256(f"{market}|{title}|{link}".encode()).hexdigest()[:20]
        source = ""
        if getattr(entry, "source", None):
            source = entry.source.get("title", "") or ""
        output.append({
            "news_id": digest, "market": market, "query": query,
            "title": title, "published_at": published, "published_at_tz": "UTC",
            "source": source, "url": link, "window_start": after,
            "window_end_exclusive": before, "collected_at": collected,
            "coverage_status": "unverified_search_index_not_complete",
        })
    return output

def crawl_date_range(query: str, market: str, start: str, end: str,
                     window_days: int = 7, pause: float = 1.0) -> list[dict]:
    rows = []
    for left, right in date_windows(start, end, window_days):
        rows.extend(search_window(query, market, left, right))
        time.sleep(pause)
    # Deterministic deduplication across overlapping search results.
    return list({row["news_id"]: row for row in rows}.values())
