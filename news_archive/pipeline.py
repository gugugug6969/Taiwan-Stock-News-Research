from __future__ import annotations
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from tqdm import tqdm
from .gdelt import fetch_day, domain_of
from .extract import extract_article
from .storage import RAW, FAIL, existing_ids, article_id, append_jsonl, rebuild_csv

TAIPEI = ZoneInfo("Asia/Taipei")


def _fetch_task(task):
    day, group_name, cfg, max_articles_per_query_day, request_delay = task
    try:
        articles = fetch_day(cfg["query"], day, max_records=max_articles_per_query_day)
        time.sleep(request_delay)
        return articles, None
    except Exception as exc:
        time.sleep(request_delay)
        return [], str(exc)


def run_backfill(start: date, end: date, groups: dict, max_articles_per_query_day: int = 250,
                 extract_full_text: bool = True, request_delay: float = 0.8) -> dict:
    if end < start:
        raise ValueError("end date must not be earlier than start date")
    known = existing_ids()
    stats = {"start": str(start), "end": str(end), "queries": 0, "search_results": 0,
             "new_records": 0, "duplicates": 0, "full_text_extracted": 0,
             "full_text_failed": 0, "query_errors": 0}
    days = (end - start).days + 1
    tasks = [(start + timedelta(days=i), key, cfg) for i in range(days) for key, cfg in groups.items()]
    fetch_tasks = [(day, key, cfg, max_articles_per_query_day, request_delay) for day, key, cfg in tasks]

    # Network requests run concurrently; deduplication and file writes stay sequential.
    with ThreadPoolExecutor(max_workers=3) as executor:
        results = executor.map(_fetch_task, fetch_tasks)
        for (day, group_name, cfg), (articles, error) in tqdm(
            zip(tasks, results), total=len(tasks), desc="GDELT daily queries"
        ):
            stats["queries"] += 1
            if error is not None:
                stats["query_errors"] += 1
                append_jsonl(FAIL, {"stage": "gdelt_query", "date": str(day), "query_group": group_name,
                                    "error": error, "collected_at_taipei": datetime.now(TAIPEI).isoformat()})
                continue

            stats["search_results"] += len(articles)
            for item in articles:
                url = (item.get("url") or "").strip()
                title = (item.get("title") or "").strip()
                source_time = item.get("seendate") or ""
                if not url or not title:
                    continue
                aid = article_id(url, title, source_time)
                if aid in known:
                    stats["duplicates"] += 1
                    continue
                text, status = ("", "not_requested")
                if extract_full_text:
                    text, status = extract_article(url)
                    time.sleep(0.2)
                try:
                    published = datetime.strptime(source_time, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
                    published_taipei = published.astimezone(TAIPEI).isoformat()
                    published_iso = published.isoformat()
                except Exception:
                    published_iso, published_taipei = source_time, ""
                record = {
                    "article_id": aid,
                    "region_group": cfg["region_group"],
                    "query_group": group_name,
                    "title": title,
                    "url": url,
                    "source_domain": domain_of(url),
                    "published_at_source": published_iso,
                    "published_at_taipei": published_taipei,
                    "collected_at_taipei": datetime.now(TAIPEI).isoformat(),
                    "snippet": item.get("seendescription") or "",
                    "language": item.get("language") or "",
                    "source_country": item.get("sourcecountry") or "",
                    "full_text": text,
                    "fetch_status": status,
                    "word_count": len(text.split()),
                    "gdelt_socialimage": item.get("socialimage") or "",
                    "source_date_query": str(day),
                }
                append_jsonl(RAW, record)
                known.add(aid)
                stats["new_records"] += 1
                if status == "full_text_extracted":
                    stats["full_text_extracted"] += 1
                elif status != "not_requested":
                    stats["full_text_failed"] += 1
                if text == "" and status not in ("not_requested",):
                    append_jsonl(FAIL, {"article_id": aid, "url": url, "title": title,
                                        "fetch_status": status, "query_group": group_name})

    stats["final_unique_rows"] = rebuild_csv()
    stats["completed_at_taipei"] = datetime.now(TAIPEI).isoformat()
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    Path("data/processed/run_report.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")
    return stats
