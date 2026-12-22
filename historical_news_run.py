"""Resumable historical news discovery runner.

The runner stores each successful window immediately, retains raw RSS XML,
and retries transient request failures. It does not collect article bodies.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import date

import pandas as pd
import requests

from config import FEED_QUERIES, OUTPUT_DIR
from historical_news_search import date_windows, save_raw_response, search_window

STATE_PATH = "data/state/historical_news_state.json"
ERROR_PATH = "data/logs/historical_news_errors.csv"
RAW_PATH = os.path.join(OUTPUT_DIR, "historical_news_raw.csv")


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as stream:
            return json.load(stream)
    return {"completed": []}


def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as stream:
        json.dump(state, stream, ensure_ascii=False, indent=2)
    os.replace(temp, STATE_PATH)


def append_rows(path, rows):
    if not rows:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    frame = pd.DataFrame(rows)
    frame.to_csv(
        path, mode="a", header=not os.path.exists(path),
        index=False, encoding="utf-8-sig",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2026-12-31")
    parser.add_argument("--window-days", type=int, default=7)
    parser.add_argument("--pause", type=float, default=1.5)
    parser.add_argument("--retries", type=int, default=5)
    parser.add_argument("--backup-every", type=int, default=24,
                        help="Create a verified backup every N completed windows; 0 disables periodic backups.")
    args = parser.parse_args()
    if args.backup_every < 0:
        parser.error("--backup-every must be >= 0")

    # Validate range before creating or modifying files.
    list(date_windows(args.start, args.end, args.window_days))
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(ERROR_PATH), exist_ok=True)
    state = load_state()
    completed = set(state.get("completed", []))
    known_ids = set()
    if os.path.exists(RAW_PATH):
        try:
            known_ids = set(pd.read_csv(RAW_PATH, usecols=["news_id"])["news_id"].astype(str))
        except (ValueError, pd.errors.EmptyDataError):
            known_ids = set()

    total_tasks = 0
    for item in FEED_QUERIES:
        for left, right in date_windows(args.start, args.end, args.window_days):
            total_tasks += 1
            task_id = f"{item.query_id}|{left.isoformat()}|{right.isoformat()}"
            if task_id in completed:
                continue

            last_error = None
            for attempt in range(1, args.retries + 1):
                try:
                    rows, raw_xml = search_window(
                        item.query, item.market, left, right, query_id=item.query_id
                    )
                    save_raw_response(raw_xml, item.market, item.query_id, left, right)
                    new_rows = [row for row in rows if row["news_id"] not in known_ids]
                    append_rows(RAW_PATH, new_rows)
                    known_ids.update(row["news_id"] for row in new_rows)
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
                    print(f"[OK] {task_id}: fetched={len(rows)}, new={len(new_rows)}")
                    last_error = None
                    break
                except (requests.RequestException, ValueError, OSError) as exc:
                    last_error = exc
                    wait = min(60, args.pause * (2 ** (attempt - 1)))
                    print(f"[RETRY] {task_id}: attempt={attempt}/{args.retries}: {exc}")
                    if attempt < args.retries:
                        time.sleep(wait)

            if last_error is not None:
                append_rows(ERROR_PATH, [{
                    "task_id": task_id, "query_id": item.query_id,
                    "error": repr(last_error), "failed_at_utc": pd.Timestamp.now(tz="UTC").isoformat(),
                }])
                print(f"[ERROR] {task_id}: {last_error}")
            time.sleep(args.pause)

    print(f"Finished. unique_news={len(known_ids)} completed_windows={len(completed)}/{total_tasks}")
    print("Coverage is unverified. A zero-result window does not prove no news existed.")


if __name__ == "__main__":
    main()
