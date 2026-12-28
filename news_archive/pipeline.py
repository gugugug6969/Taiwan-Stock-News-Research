from __future__ import annotations

import json
import math
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from tqdm import tqdm

from .extract import extract_article
from .gdelt import configure_rate_limit, domain_of, fetch_day
from .storage import RAW, FAIL, append_jsonl, article_id, existing_ids, rebuild_csv, write_jsonl

TAIPEI = ZoneInfo("Asia/Taipei")


def _fetch_task(day: date, group_name: str, cfg: dict, max_articles_per_query_day: int):
    try:
        return fetch_day(cfg["query"], day, max_records=max_articles_per_query_day), None
    except Exception as exc:
        return [], str(exc)


def _process_result(
    day: date,
    group_name: str,
    cfg: dict,
    articles: list[dict],
    error: str | None,
    known: set[str],
    raw_handle,
    stats: dict,
    extract_full_text: bool,
    all_keywords: tuple[str, ...],
    max_articles_per_query_day: int,
) -> None:
    stats["queries"] += 1
    if error is not None:
        stats["query_errors"] += 1
        append_jsonl(
            FAIL,
            {
                "stage": "gdelt_query",
                "date": str(day),
                "query_group": group_name,
                "error": error,
                "collected_at_taipei": datetime.now(TAIPEI).isoformat(),
            },
        )
        return

    stats["search_results"] += len(articles)
    if len(articles) >= max_articles_per_query_day:
        stats["saturated_query_days"] += 1
        append_jsonl(
            FAIL,
            {
                "stage": "possible_result_cap",
                "date": str(day),
                "query_group": group_name,
                "returned": len(articles),
                "limit": max_articles_per_query_day,
                "note": "The daily query may have reached the API result cap; coverage may be incomplete.",
            },
        )

    for item in articles:
        url = (item.get("url") or "").strip()
        title = (item.get("title") or "").strip()
        source_time = item.get("seendate") or ""
        if not url or not title:
            continue

        required_keyword = cfg.get("required_title_keyword")
        if required_keyword and required_keyword not in title:
            stats["strict_title_rejected"] += 1
            continue
        matched_keywords = [keyword for keyword in all_keywords if keyword in title]
        if all_keywords and not matched_keywords:
            stats["strict_title_rejected"] += 1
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
        except (TypeError, ValueError):
            stats["invalid_timestamp_rejected"] += 1
            continue
        published_taipei = published.astimezone(TAIPEI).isoformat()
        published_iso = published.isoformat()

        record = {
            "article_id": aid,
            "region_group": cfg["region_group"],
            "query_group": group_name,
            "matched_keywords": ";".join(matched_keywords),
            "title": title,
            "url": url,
            "source_domain": domain_of(url),
            "gdelt_seendate_utc": published_iso,
            "gdelt_seendate_taipei": published_taipei,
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
        write_jsonl(raw_handle, record)
        known.add(aid)
        stats["new_records"] += 1

        if status == "full_text_extracted":
            stats["full_text_extracted"] += 1
        elif status != "not_requested":
            stats["full_text_failed"] += 1
            append_jsonl(
                FAIL,
                {
                    "article_id": aid,
                    "url": url,
                    "title": title,
                    "fetch_status": status,
                    "query_group": group_name,
                },
            )


def run_backfill(
    start: date,
    end: date,
    groups: dict,
    max_articles_per_query_day: int = 250,
    extract_full_text: bool = True,
    max_workers: int = 6,
    requests_per_second: float = 1.5,
) -> dict:
    if end < start:
        raise ValueError("end date must not be earlier than start date")
    if not 1 <= max_workers <= 10:
        raise ValueError("max_workers must be between 1 and 10")
    if not 1 <= max_articles_per_query_day <= 250:
        raise ValueError("max_articles_per_query_day must be between 1 and 250")
    if not math.isfinite(requests_per_second) or requests_per_second <= 0 or requests_per_second > 5:
        raise ValueError("requests_per_second must be greater than 0 and no more than 5")
    if not groups:
        raise ValueError("at least one GDELT query group is required")

    started = time.monotonic()
    configure_rate_limit(requests_per_second)
    known = existing_ids()
    stats = {
        "start": str(start),
        "end": str(end),
        "queries": 0,
        "search_results": 0,
        "strict_title_rejected": 0,
        "invalid_timestamp_rejected": 0,
        "saturated_query_days": 0,
        "new_records": 0,
        "duplicates": 0,
        "full_text_extracted": 0,
        "full_text_failed": 0,
        "query_errors": 0,
        "max_workers": max_workers,
        "requests_per_second_limit": requests_per_second,
    }

    all_keywords = tuple(dict.fromkeys(
        cfg["required_title_keyword"]
        for cfg in groups.values()
        if cfg.get("required_title_keyword")
    ))
    if not all_keywords:
        raise ValueError("strict backfill requires required_title_keyword in every search group")

    days = (end - start).days + 1
    tasks = [
        (start + timedelta(days=i), key, cfg)
        for i in range(days)
        for key, cfg in groups.items()
    ]
    # Small chunks bound memory while allowing results to be committed in a
    # stable order (important when the same article matches multiple groups).
    chunk_size = max(max_workers * 8, max_workers)
    Path("data/processed").mkdir(parents=True, exist_ok=True)
    RAW.parent.mkdir(parents=True, exist_ok=True)

    with RAW.open("a", encoding="utf-8") as raw_handle:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            with tqdm(total=len(tasks), desc="GDELT queries", unit="query", mininterval=2) as progress:
                for offset in range(0, len(tasks), chunk_size):
                    chunk = tasks[offset : offset + chunk_size]
                    futures = {
                        executor.submit(_fetch_task, day, group_name, cfg, max_articles_per_query_day): i
                        for i, (day, group_name, cfg) in enumerate(chunk)
                    }
                    completed: dict[int, tuple[list[dict], str | None]] = {}
                    for future in as_completed(futures):
                        completed[futures[future]] = future.result()
                        progress.update(1)

                    # Write in the original day/query-group order, not network
                    # completion order, so duplicate ownership stays repeatable.
                    for i in sorted(completed):
                        day, group_name, cfg = chunk[i]
                        articles, error = completed[i]
                        _process_result(
                            day,
                            group_name,
                            cfg,
                            articles,
                            error,
                            known,
                            raw_handle,
                            stats,
                            extract_full_text,
                            all_keywords,
                            max_articles_per_query_day,
                        )
                    raw_handle.flush()

    stats["final_unique_rows"] = rebuild_csv()
    stats["duration_seconds"] = round(time.monotonic() - started, 2)
    stats["completed_at_taipei"] = datetime.now(TAIPEI).isoformat()
    Path("data/processed/run_report.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return stats
