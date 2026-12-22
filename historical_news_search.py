"""Historical Google News RSS discovery with raw-response retention.

Google News date operators are a discovery mechanism, not a complete archive.
This module deliberately does not fetch article bodies or bypass access controls.
"""
from __future__ import annotations

import hashlib
import html
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

import feedparser
import requests
from dateutil import parser as date_parser

from config import GOOGLE_NEWS_RSS, SOURCE_RESPONSE_DIR, USER_AGENT


def date_windows(start: str, end: str, window_days: int = 7):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last or window_days < 1:
        raise ValueError("Invalid date range/window")
    cursor = first
    while cursor <= last:
        stop = min(cursor + timedelta(days=window_days), last + timedelta(days=1))
        yield cursor, stop
        cursor = stop


def _stable_id(market: str, title: str, url: str) -> str:
    raw = f"{market}|{title.strip()}|{url.strip()}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:20]


def _clean_html(value: str) -> str:
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\\s+", " ", html.unescape(value)).strip()


def _parse_published(raw: str):
    """Return raw timestamp, source timezone label, UTC and Taipei timestamps."""
    if not raw:
        return "", "unknown", "", ""
    try:
        parsed = date_parser.parse(raw)
        if parsed.tzinfo is None:
            return raw, "unknown", "", ""
        utc_value = parsed.astimezone(timezone.utc)
        taipei_value = utc_value.astimezone(__import__("zoneinfo").ZoneInfo("Asia/Taipei"))
        return raw, str(parsed.tzinfo), utc_value.isoformat(), taipei_value.isoformat()
    except (ValueError, TypeError, OverflowError):
        return raw, "unknown", "", ""


def search_window(
    query: str, market: str, start: date, end_exclusive: date, query_id: str = ""
) -> tuple[list[dict], bytes]:
    if start >= end_exclusive:
        raise ValueError("start must be earlier than end_exclusive")
    after, before = start.isoformat(), end_exclusive.isoformat()
    full_query = f"{query} after:{after} before:{before}"
    params = {
        "q": full_query,
        "hl": "zh-TW" if market == "TW" else "en-US",
        "gl": "TW" if market == "TW" else "US",
        "ceid": "TW:zh-Hant" if market == "TW" else "US:en",
    }
    response = requests.get(
        f"{GOOGLE_NEWS_RSS}?{urlencode(params)}",
        headers={"User-Agent": USER_AGENT},
        timeout=40,
    )
    response.raise_for_status()
    raw_xml = response.content
    feed = feedparser.parse(raw_xml)
    collected = datetime.now(timezone.utc).isoformat()
    rows = []
    for entry in feed.entries:
        title = (getattr(entry, "title", "") or "").strip()
        link = (getattr(entry, "link", "") or "").strip()
        if not title or not link:
            continue
        published_raw, source_timezone, published_utc, published_taipei = _parse_published(
            getattr(entry, "published", "") or ""
        )
        summary = _clean_html(getattr(entry, "summary", "") or "")
        source = ""
        if getattr(entry, "source", None):
            source = entry.source.get("title", "") or ""
        rows.append({
            "news_id": _stable_id(market, title, link),
            "market": market,
            "query_id": query_id,
            "query": query,
            "title": title,
            "summary": summary,
            "content": "",
            "content_status": "not_attempted",
            "published_raw": published_raw,
            "source_timezone": source_timezone,
            "published_at_utc": published_utc,
            "published_at_taipei": published_taipei,
            "source": source,
            "url": link,
            "window_start": after,
            "window_end_exclusive": before,
            "collected_at_utc": collected,
            "coverage_status": "unverified_search_index_not_complete",
        })
    return rows, raw_xml


def save_raw_response(raw_xml: bytes, market: str, query_id: str,
                      start: date, end_exclusive: date) -> Path:
    safe_query = re.sub(r"[^A-Za-z0-9_-]+", "_", query_id or "UNNAMED")
    folder = Path(SOURCE_RESPONSE_DIR) / f"{market.lower()}_news" / safe_query
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{start.isoformat()}_{end_exclusive.isoformat()}.xml"
    path.write_bytes(raw_xml)
    return path
