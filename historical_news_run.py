"""Resumable date-window news collection runner.

Run one date window at a time and persist after every successful window so an
interrupted multi-year job can resume without discarding completed work.
"""
import argparse
import json
import os
import time
from datetime import date

import pandas as pd

from config import FEED_QUERIES, OUTPUT_DIR
from historical_news_search import date_windows, search_window

STATE_PATH = "data/state/historical_news_state.json"
ERROR_PATH = "data/logs/historical_news_errors.csv"
RAW_PATH = os.path.join(OUTPUT_DIR, "historical_news_raw.csv")

def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"completed": []}

def save_state(state):
    os.makedirs(os.path.dirname(STATE_PATH), exist_ok=True)
    temp = STATE_PATH + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(temp, STATE_PATH)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2026-12-22")
    parser.add_argument("--window-days", type=int, default=7)
    parser.add_argument("--pause", type=float, default=1.5)
    args = parser.parse_args()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(os.path.dirname(ERROR_PATH), exist_ok=True)
    state = load_state()
    completed = set(state.get("completed", []))
    if os.path.exists(RAW_PATH):
        existing = pd.read_csv(RAW_PATH).to_dict("records")
    else:
        existing = []
    known_ids = {str(row.get("news_id", "")) for row in existing}

    errors = []
    for item in FEED_QUERIES:
        for left, right in date_windows(args.start, args.end, args.window_days):
            task_id = f"{item.market}|{item.category}|{left.isoformat()}|{right.isoformat()}"
            if task_id in completed:
                continue
            try:
                rows = search_window(item.query, item.market, left, right)
                new_rows = [r for r in rows if r["news_id"] not in known_ids]
                if new_rows:
                    existing.extend(new_rows)
                    known_ids.update(r["news_id"] for r in new_rows)
                    pd.DataFrame(existing).to_csv(RAW_PATH, index=False, encoding="utf-8-sig")
                completed.add(task_id)
                state["completed"] = sorted(completed)
                state["last_successful_task"] = task_id
                save_state(state)
                print(f"[OK] {task_id}: fetched={len(rows)}, new={len(new_rows)}")
            except Exception as exc:
                errors.append({"task_id": task_id, "error": repr(exc)})
                pd.DataFrame(errors).to_csv(ERROR_PATH, index=False, encoding="utf-8-sig")
                print(f"[ERROR] {task_id}: {exc}")
            time.sleep(args.pause)

    print(f"Finished. unique_news={len(known_ids)} completed_windows={len(completed)}")
    print("Coverage remains unverified; inspect source/date distribution before research use.")

if __name__ == "__main__":
    main()
