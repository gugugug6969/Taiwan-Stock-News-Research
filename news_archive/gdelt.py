from __future__ import annotations

import email.utils
import random
import threading
import time
from datetime import date, datetime, time as dtime, timezone
from zoneinfo import ZoneInfo
from urllib.parse import urlsplit

import requests

ENDPOINT = "https://api.gdeltproject.org/api/v2/doc/doc"
_thread_state = threading.local()


class _RequestPacer:
    """A process-wide request pacer shared by all worker threads."""

    def __init__(self, requests_per_second: float) -> None:
        self._lock = threading.Lock()
        self._interval = 1.0 / requests_per_second
        self._next_slot = 0.0
        self._cooldown_until = 0.0

    def configure(self, requests_per_second: float) -> None:
        if requests_per_second <= 0:
            raise ValueError("requests_per_second must be greater than zero")
        with self._lock:
            self._interval = 1.0 / requests_per_second
            self._next_slot = 0.0
            self._cooldown_until = 0.0

    def wait_turn(self) -> None:
        with self._lock:
            now = time.monotonic()
            slot = max(now, self._next_slot, self._cooldown_until)
            self._next_slot = slot + self._interval
        delay = slot - time.monotonic()
        if delay > 0:
            time.sleep(delay)

    def cooldown(self, seconds: float) -> None:
        if seconds <= 0:
            return
        with self._lock:
            until = time.monotonic() + seconds
            self._cooldown_until = max(self._cooldown_until, until)
            self._next_slot = max(self._next_slot, self._cooldown_until)


_REQUEST_PACER = _RequestPacer(requests_per_second=1.5)


def configure_rate_limit(requests_per_second: float) -> None:
    """Set one shared request rate for the complete backfill run."""
    _REQUEST_PACER.configure(requests_per_second)


def _session() -> requests.Session:
    session = getattr(_thread_state, "session", None)
    if session is None:
        session = requests.Session()
        session.headers.update(
            {"User-Agent": "TaiwanFinancialNewsArchive/1.0 (research; contact: repository owner)"}
        )
        _thread_state.session = session
    return session


def _retry_after_seconds(response: requests.Response | None, fallback: float) -> float:
    if response is None:
        return fallback
    value = response.headers.get("Retry-After", "").strip()
    if not value:
        return fallback
    try:
        return max(0.0, min(float(value), 180.0))
    except ValueError:
        try:
            retry_at = email.utils.parsedate_to_datetime(value)
            if retry_at.tzinfo is None:
                retry_at = retry_at.replace(tzinfo=timezone.utc)
            remaining = (retry_at - datetime.now(timezone.utc)).total_seconds()
            return max(0.0, min(remaining, 180.0))
        except (TypeError, ValueError, OverflowError):
            return fallback


def fetch_day(query: str, day: date, max_records: int = 250, retries: int = 5) -> list[dict]:
    taipei = ZoneInfo("Asia/Taipei")
    local_start = datetime.combine(day, dtime.min, tzinfo=taipei)
    local_end = datetime.combine(day, dtime.max.replace(microsecond=0), tzinfo=taipei)
    start = local_start.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")
    end = local_end.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")
    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": min(max_records, 250),
        "startdatetime": start,
        "enddatetime": end,
        "sort": "HybridRel",
    }

    last_error: Exception | None = None
    for attempt in range(retries):
        _REQUEST_PACER.wait_turn()
        try:
            response = _session().get(ENDPOINT, params=params, timeout=(10, 45))
            response.raise_for_status()
            payload = response.json()
            articles = payload.get("articles", []) or []
            if not isinstance(articles, list):
                raise ValueError("GDELT response 'articles' field is not a list")
            return articles
        except requests.HTTPError as exc:
            last_error = exc
            response = exc.response
            status = response.status_code if response is not None else None
            if status is not None and 400 <= status < 500 and status != 429:
                raise RuntimeError(f"GDELT rejected request (HTTP {status}) for {day}: {exc}") from exc
            fallback = min((15 if status == 429 else 5) * (2 ** attempt), 120)
            delay = _retry_after_seconds(response, float(fallback))
            if status in (429, 500, 502, 503, 504):
                _REQUEST_PACER.cooldown(delay)
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            delay = min(2 ** attempt, 30) + random.uniform(0.0, 0.25)
        if attempt < retries - 1:
            time.sleep(delay)

    raise RuntimeError(f"GDELT request failed for {day} after {retries} attempts: {last_error}") from last_error


def domain_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""
