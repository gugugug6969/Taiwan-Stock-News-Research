"""Collect official US/Taiwan release calendars without paid API keys."""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from official_calendar_sources import collect_official_calendars

RAW_DIR = Path("data/raw/economic_calendar")
SOURCE_DIR = Path("data/source_responses/economic_calendar")
STATE_PATH = Path("data/state/official_economic_calendar_state.json")
ERROR_PATH = Path("data/logs/official_economic_calendar_errors.csv")
OUTPUT = RAW_DIR / "official_economic_calendar.csv"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2026-12-23")
    parser.add_argument("--no-backup", action="store_true")
    args = parser.parse_args()
    first, last = date.fromisoformat(args.start), date.fromisoformat(args.end)
    if first > last:
        parser.error("--start must be <= --end")

    for path in (RAW_DIR, SOURCE_DIR, STATE_PATH.parent, ERROR_PATH.parent):
        path.mkdir(parents=True, exist_ok=True)

    all_rows, errors, source_status = [], [], []
    for country, key, rows, raw, url, error in collect_official_calendars(first.year, last.year):
        raw_path = SOURCE_DIR / country.lower() / f"{key}.html"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        if raw:
            raw_path.write_bytes(raw)
        filtered = [r for r in rows if args.start <= r["event_date"] <= args.end]
        all_rows.extend(filtered)
        source_status.append({
            "country": country, "source_key": key, "url": url,
            "raw_path": str(raw_path) if raw else None,
            "parsed_rows_in_range": len(filtered),
            "status": "error" if error or not raw else ("ok" if filtered else "empty_or_unparsed"),
            "error": error,
        })
        if error:
            errors.append({"source_key": key, "url": url, "error": error})

    # Stable de-duplication, retaining independent official source records.
    unique = {}
    for row in all_rows:
        identity = (row["country"], row["event_date"], row["event_name"], row["source"])
        unique[identity] = row
    all_rows = sorted(unique.values(), key=lambda r: (r["event_date"], r["country"], r["event_name"]))

    if all_rows:
        temp = OUTPUT.with_suffix(".csv.tmp")
        with temp.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=list(all_rows[0].keys()))
            writer.writeheader()
            writer.writerows(all_rows)
        os.replace(temp, OUTPUT)

    state = {
        "start": args.start, "end": args.end,
        "sources": source_status,
        "total_events": len(all_rows),
        "completed_at_utc": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat(),
        "note": "Official release schedules only. Forecast/consensus and actual values are not supplied by these calendar pages.",
    }
    temp_state = STATE_PATH.with_suffix(".json.tmp")
    temp_state.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp_state, STATE_PATH)

    for item in source_status:
        if item["status"] == "empty_or_unparsed":
            errors.append({
                "source_key": item["source_key"],
                "url": item["url"],
                "error": "Source returned HTML but no dated events were parsed; inspect saved raw HTML before treating coverage as complete.",
            })
    if errors:
        with ERROR_PATH.open("w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=["source_key", "url", "error"])
            writer.writeheader()
            writer.writerows(errors)

    print(f"Official calendar events: {len(all_rows)}")
    for item in source_status:
        print(f"[{item['status'].upper()}] {item['country']} {item['source_key']}: "
              f"{item['parsed_rows_in_range']} events; raw={item['raw_path']}")
    print(f"CSV: {OUTPUT}")
    print(f"State: {STATE_PATH}")
    if errors:
        print(f"Some official sources failed or returned no parseable events; inspect {ERROR_PATH}", flush=True)
    if not args.no_backup and all_rows:
        subprocess.run([sys.executable, "scripts/backup_data.py"], check=True)
    if errors:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
