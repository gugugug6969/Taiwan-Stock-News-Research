from __future__ import annotations
import time
import requests
from threading import local
from datetime import date, datetime, time as dtime
from urllib.parse import urlsplit

ENDPOINT = "https://api.gdeltproject.org/api/v2/doc/doc"
_thread_state = local()


def _session():
    session = getattr(_thread_state, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update({"User-Agent": "TaiwanFinancialNewsArchive/1.0 (research; contact: repository owner)"})
        _thread_state.session = session
    return session


def fetch_day(query: str, day: date, max_records: int = 250, retries: int = 5) -> list[dict]:
    start = datetime.combine(day, dtime.min).strftime("%Y%m%d%H%M%S")
    end = datetime.combine(day, dtime.max.replace(microsecond=0)).strftime("%Y%m%d%H%M%S")
    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": min(max_records, 250),
        "startdatetime": start,
        "enddatetime": end,
        "sort": "HybridRel",
    }
    for attempt in range(retries):
        try:
            response = _session().get(ENDPOINT, params=params, timeout=45)
            response.raise_for_status()
            payload = response.json()
            return payload.get("articles", []) or []
        except (requests.RequestException, ValueError) as exc:
            if attempt == retries - 1:
                raise RuntimeError(f"GDELT request failed for {day}: {exc}") from exc
            time.sleep(min(2 ** attempt, 30))
    return []


def domain_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""
