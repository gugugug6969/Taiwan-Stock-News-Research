"""Trading Economics historical economic-calendar client.

Requires TE_API_KEY. Raw response bytes are returned for archival. Historical
Forecast/Previous values are not assumed to be point-in-time vintages.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import requests

BASE = "https://api.tradingeconomics.com"


def fetch_calendar(
    country: str, start: str, end: str, api_key: str | None = None
) -> tuple[list[dict], bytes]:
    key = api_key or os.getenv("TE_API_KEY")
    if not key:
        raise RuntimeError("Missing TE_API_KEY environment variable")
    from datetime import date
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError("start must be <= end")

    url = f"{BASE}/calendar/country/{quote(country, safe='')}/{start}/{end}"
    response = requests.get(url, params={"c": key, "f": "json"}, timeout=45)
    response.raise_for_status()
    raw_json = response.content
    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError(f"Unexpected calendar response type: {type(payload).__name__}")

    retrieved = datetime.now(timezone.utc).isoformat()
    rows = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        row = dict(item)
        row.update({
            "requested_country": country,
            "requested_start": start,
            "requested_end": end,
            "provider": "Trading Economics",
            "retrieved_at_utc": retrieved,
            "vintage_status": "historical_response_pit_not_verified",
        })
        rows.append(row)
    return rows, raw_json
