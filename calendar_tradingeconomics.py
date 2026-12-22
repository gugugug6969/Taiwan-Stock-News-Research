"""Trading Economics historical economic-calendar client.

Requires TE_API_KEY. This retrieves historical calendar fields exposed by the
account. Do not assume Forecast/Previous are point-in-time vintages unless the
account's PIT entitlement and the provider's vintage semantics are verified.
"""
import os
from datetime import date
from urllib.parse import quote

import requests

BASE = "https://api.tradingeconomics.com"

def fetch_calendar(country: str, start: str, end: str, api_key: str | None = None) -> list[dict]:
    key = api_key or os.getenv("TE_API_KEY")
    if not key:
        raise RuntimeError("Missing TE_API_KEY environment variable")
    # Validate ISO dates before constructing the URL.
    date.fromisoformat(start)
    date.fromisoformat(end)
    if start > end:
        raise ValueError("start must be <= end")
    url = f"{BASE}/calendar/country/{quote(country, safe='')}/{start}/{end}"
    response = requests.get(url, params={"c": key, "f": "json"}, timeout=45)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list):
        raise ValueError(f"Unexpected calendar response: {payload!r}")
    rows = []
    for item in payload:
        row = dict(item)
        row["requested_country"] = country
        row["requested_start"] = start
        row["requested_end"] = end
        row["provider"] = "Trading Economics"
        row["retrieved_at_utc"] = __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat()
        row["vintage_status"] = "historical_response_pit_not_verified"
        rows.append(row)
    return rows
