"""Resumable monthly historical economic-calendar collector.

This script is opt-in. It preserves raw provider JSON, checkpoints successful
monthly partitions, and retries transient request or persistence failures.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from calendar_tradingeconomics import fetch_calendar

STATE_PATH = Path("data/state/economic_calendar_state.json")
ERROR_PATH = Path("data/logs/economic_calendar_errors.csv")
RAW_DIR = Path("data/raw/economic_calendar")
RESPONSE_DIR = Path("data/source_responses/economic_calendar")


def month_ranges(start: str, end: str):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first > last:
        raise ValueError("start must be <= end")
    year, month = first.year, first.month
    while (year, month) <= (last.year, last.month):
        month_start = date(year, month, 1)
        next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
        left = max(first, month_start)
        right = min(last, date.fromordinal(next_month.toordinal() - 1))
        yield left.isoformat(), right.isoformat()
        year, month = next_month.year, next_month.month


def load_state():
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"completed": []}


def save_state(state):
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE_PATH.with_suffix(".json.tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, STATE_PATH)


def write_partition(path: Path, rows: list[dict]):
    """Atomically replace a country/month CSV partition, making retries idempotent."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    pd.DataFrame(rows).to_csv(temp, index=False, encoding="utf-8-sig")
    os.replace(temp, path)


def append_rows(path: Path, rows: list[dict]):
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(
        path, mode="a", header=not path.exists(), index=False, encoding="utf-8-sig"
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2026-12-31")
    parser.add_argument("--countries", nargs="+", default=["united states", "taiwan"])
    parser.add_argument("--pause", type=float, default=1.5)
    parser.add_argument("--retries", type=int, default=5)
    parser.add_argument("--backup-every", type=int, default=12,
                        help="Create a verified backup every N completed country-months; 0 disables periodic backups.")
    args = parser.parse_args()
    if args.backup_every < 0:
        parser.error("--backup-every must be >= 0")

    try:
        windows = list(month_ranges(args.start, args.end))
    except ValueError as exc:
        parser.error(str(exc))
    if args.pause < 0 or args.retries < 1:
        parser.error("--pause must be >= 0 and --retries must be >= 1")
    if not args.countries:
        parser.error("at least one country is required")

    for directory in (RAW_DIR, RESPONSE_DIR, STATE_PATH.parent, ERROR_PATH.parent):
        directory.mkdir(parents=True, exist_ok=True)

    state = load_state()
    completed = set(state.get("completed", []))
    total = len(args.countries) * len(windows)

    for country in args.countries:
        country_key = re.sub(r"[^a-z0-9_-]+", "_", country.lower()).strip("_")
        for start, end in windows:
            task_id = f"{country_key}|{start}|{end}"
            if task_id in completed:
                continue

            last_error = None
            for attempt in range(1, args.retries + 1):
                try:
                    rows, raw_json = fetch_calendar(country, start, end)

                    response_dir = RESPONSE_DIR / country_key
                    response_dir.mkdir(parents=True, exist_ok=True)
                    response_path = response_dir / f"{start}_{end}.json"
                    temp_response = response_path.with_suffix(".json.tmp")
                    temp_response.write_bytes(raw_json)
                    os.replace(temp_response, response_path)

                    # Empty event months remain represented by the raw JSON response;
                    # avoid writing a zero-column CSV that pandas cannot read later.
                    if rows:
                        partition = RAW_DIR / country_key / f"{start[:7]}.csv"
                        write_partition(partition, rows)

                    completed.add(task_id)
                    state["completed"] = sorted(completed)
                    state["last_successful_task"] = task_id
                    state["last_successful_at_utc"] = pd.Timestamp.now(tz="UTC").isoformat()
                    save_state(state)
                    successful_since_backup = int(state.get("successful_since_backup", 0)) + 1
                    state["successful_since_backup"] = successful_since_backup
                    if args.backup_every and successful_since_backup >= args.backup_every:
                        import subprocess, sys
                        subprocess.run([sys.executable, "scripts/backup_data.py"], check=True)
                        state["successful_since_backup"] = 0
                        save_state(state)
                    print(f"[OK] {task_id}: rows={len(rows)}; raw={response_path}")
                    last_error = None
                    break
                except (requests.RequestException, ValueError, OSError) as exc:
                    last_error = exc
                    if attempt < args.retries:
                        wait = min(60, args.pause * (2 ** (attempt - 1)))
                        print(f"[RETRY] {task_id}: {attempt}/{args.retries}: {exc}")
                        time.sleep(wait)

            if last_error is not None:
                append_rows(ERROR_PATH, [{
                    "task_id": task_id,
                    "country": country,
                    "error": repr(last_error),
                    "failed_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
                }])
                print(f"[ERROR] {task_id}: {last_error}")
            time.sleep(args.pause)

    print(f"Finished. completed_windows={len(completed)}/{total}")
    print("Forecast/Previous vintage status remains PIT-unverified; do not treat as point-in-time data.")


if __name__ == "__main__":
    main()
