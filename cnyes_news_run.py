"""Supplementary historical Taiwan financial-news collector using Tw_stock_crawer.

The upstream CNYES adapter documents an empirically tested lookback of about
two years. This runner deliberately clamps the requested range to the most
recent 730 days and keeps Google News discovery for earlier dates.

Raw CNYES API JSON is retained page-by-page. A daily CSV partition is replaced
atomically, and a date is checkpointed only after every page succeeds.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parent
STATE_PATH = ROOT / "data/state/cnyes_news_state.json"
ERROR_PATH = ROOT / "data/logs/cnyes_news_errors.csv"
RAW_ROOT = ROOT / "data/source_responses/tw_news/cnyes"
OUT_ROOT = ROOT / "data/raw/tw_news/cnyes"
TW = ZoneInfo("Asia/Taipei")
UTC = timezone.utc


def effective_start(requested_start: str, end: str, lookback_days: int = 730) -> date:
    first, last = date.fromisoformat(requested_start), date.fromisoformat(end)
    if first > last:
        raise ValueError("--start must be <= --end")
    earliest = last - timedelta(days=lookback_days - 1)
    return max(first, earliest)


def stable_news_id(url: str) -> str:
    return hashlib.sha256(("CNYES|" + url.strip()).encode("utf-8")).hexdigest()[:24]


def normalize_articles(articles: list[dict], raw_timestamps: dict[str, int] | None = None) -> list[dict]:
    rows = []
    for article in articles:
        day = str(article.get("Date", "")).strip()
        clock = str(article.get("Time", "") or "00:00:00").strip()
        published_tw = datetime.fromisoformat(f"{day}T{clock}").replace(tzinfo=TW)
        url = str(article.get("url", "")).strip()
        if not url:
            continue
        rows.append({
            "news_id": stable_news_id(url),
            "market": "TW",
            "query_id": "cnyes_tw_stock",
            "query": "CNYES Taiwan stock news category",
            "title": str(article.get("Head", "") or "").strip(),
            "summary": str(article.get("HashTag", "") or ""),
            "content": str(article.get("Content", "") or ""),
            "content_status": "available" if article.get("Content") else "empty",
            "published_raw": str((raw_timestamps or {}).get(url.rsplit("/", 1)[-1], "")),
            "source_timezone": "Asia/Taipei",
            "published_at_utc": published_tw.astimezone(UTC).isoformat(),
            "published_at_taipei": published_tw.isoformat(),
            "source": "CNYES",
            "url": url,
            "window_start": day,
            "window_end_exclusive": (date.fromisoformat(day) + timedelta(days=1)).isoformat(),
            "collected_at_utc": datetime.now(UTC).isoformat(),
            "coverage_status": "source_specific_archive_empirically_limited_about_2y",
        })
    return rows


def load_state() -> dict:
    if STATE_PATH.exists():
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    return {"completed_dates": []}


def save_state(state: dict) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    temp = STATE_PATH.with_suffix(".json.tmp")
    temp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, STATE_PATH)


def save_raw(payload: dict, day: date, page: int) -> Path:
    folder = RAW_ROOT / day.strftime("%Y") / day.strftime("%m") / day.strftime("%d")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"page_{page:03d}.json"
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    os.replace(temp, path)
    return path


def save_partition(rows: list[dict], day: date) -> None:
    if not rows:
        return
    folder = OUT_ROOT / day.strftime("%Y") / day.strftime("%m")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{day.isoformat()}.csv"
    temp = path.with_suffix(".csv.tmp")
    pd.DataFrame(rows).to_csv(temp, index=False, encoding="utf-8-sig")
    os.replace(temp, path)


def append_error(day: date, error: Exception) -> None:
    ERROR_PATH.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{
        "date": day.isoformat(),
        "error": repr(error),
        "failed_at_utc": datetime.now(UTC).isoformat(),
    }]).to_csv(
        ERROR_PATH, mode="a", header=not ERROR_PATH.exists(),
        index=False, encoding="utf-8-sig",
    )


def collect_day(day: date, page_pause: float = 0.5) -> tuple[list[dict], int]:
    try:
        from tw_crawler.cnyes_news import (
            MAX_PAGES, _date_range_timestamps, fetch_news_page, parse_news_items,
        )
    except ImportError as exc:
        raise RuntimeError(
            "Missing optional dependency. Install it with: "
            "pip install -r requirements-external.txt"
        ) from exc
    start_at, end_at = _date_range_timestamps(day.isoformat())
    page, last_page = 1, 1
    articles: list[dict] = []
    raw_timestamps: dict[str, int] = {}
    while page <= last_page:
        if page > MAX_PAGES:
            raise RuntimeError(f"Source pagination cap reached: {MAX_PAGES} pages")
        payload = fetch_news_page(page, start_at=start_at, end_at=end_at)
        save_raw(payload, day, page)
        items_data = payload.get("items", {})
        news_list = items_data.get("data", [])
        if page == 1:
            last_page = int(items_data.get("last_page", 1) or 1)
        if not news_list:
            break
        for item in news_list:
            if item.get("newsId") is not None and item.get("publishAt") is not None:
                raw_timestamps[str(item["newsId"])] = int(item["publishAt"])
        matched, _ = parse_news_items(news_list, day.isoformat())
        articles.extend(matched)
        page += 1
        if page <= last_page:
            time.sleep(page_pause)
    return normalize_articles(articles, raw_timestamps), page - 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", default="2024-12-23")
    parser.add_argument("--end", default="2026-12-22")
    parser.add_argument("--pause", type=float, default=1.0)
    parser.add_argument("--page-pause", type=float, default=0.5)
    parser.add_argument("--backup-every", type=int, default=100)
    parser.add_argument("--lookback-days", type=int, default=730)
    args = parser.parse_args()
    if min(args.pause, args.page_pause) < 0 or args.backup_every < 0 or args.lookback_days < 1:
        parser.error("pauses/backup interval must be nonnegative and lookback-days >= 1")

    first = effective_start(args.start, args.end, args.lookback_days)
    last = date.fromisoformat(args.end)
    if first.isoformat() != args.start:
        print(
            f"[NOTICE] CNYES lookback is limited to about {args.lookback_days} days; "
            f"clamped start from {args.start} to {first.isoformat()}. "
            "Earlier Taiwan news remains covered by the separate discovery track.",
            flush=True,
        )

    state = load_state()
    completed = set(state.get("completed_dates", []))
    total = (last - first).days + 1
    new_rows = 0
    for offset in range(total):
        day = first + timedelta(days=offset)
        key = day.isoformat()
        if key in completed:
            continue
        try:
            rows, pages = collect_day(day, args.page_pause)
            save_partition(rows, day)
            completed.add(key)
            state["completed_dates"] = sorted(completed)
            state["last_successful_date"] = key
            state["successful_since_backup"] = int(state.get("successful_since_backup", 0)) + 1
            save_state(state)
            new_rows += len(rows)
            print(f"[OK] {key}: articles={len(rows)} pages={pages}", flush=True)
            if args.backup_every and state["successful_since_backup"] >= args.backup_every:
                import subprocess, sys
                subprocess.run([sys.executable, "scripts/backup_data.py"], cwd=ROOT, check=True)
                state["successful_since_backup"] = 0
                save_state(state)
        except Exception as exc:
            append_error(day, exc)
            print(f"[ERROR] {key}: {exc}", flush=True)
        time.sleep(args.pause)

    print(
        f"Finished CNYES: completed_dates={len(completed)}/{total}; "
        f"new_articles_this_run={new_rows}",
        flush=True,
    )


if __name__ == "__main__":
    main()
