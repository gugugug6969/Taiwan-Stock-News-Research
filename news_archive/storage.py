from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
from typing import TextIO

RAW = Path("data/raw/gdelt_articles.jsonl")
OUT = Path("data/processed/news_archive.csv")
FAIL = Path("data/processed/failures.jsonl")

FIELDNAMES = [
    "article_id",
    "region_group",
    "query_group",
    "matched_keywords",
    "title",
    "url",
    "source_domain",
    "gdelt_seendate_utc",
    "gdelt_seendate_taipei",
    "collected_at_taipei",
    "snippet",
    "language",
    "source_country",
    "full_text",
    "fetch_status",
    "word_count",
    "gdelt_socialimage",
    "source_date_query",
]


def article_id(url: str, title: str, published: str) -> str:
    key = (url.strip().lower() or f"{title.strip()}|{published}").encode("utf-8", "ignore")
    return hashlib.sha256(key).hexdigest()


def existing_ids() -> set[str]:
    if not RAW.exists():
        return set()
    found: set[str] = set()
    with RAW.open("r", encoding="utf-8") as handle:
        for line in handle:
            try:
                found.add(json.loads(line)["article_id"])
            except (json.JSONDecodeError, KeyError, TypeError):
                continue
    return found


def write_jsonl(handle: TextIO, record: dict) -> None:
    handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        write_jsonl(handle, record)


def rebuild_csv() -> int:
    """Rebuild a stable, deduplicated CSV using the standard library only."""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows_by_id: dict[str, dict] = {}

    if RAW.exists():
        with RAW.open("r", encoding="utf-8") as handle:
            for line in handle:
                try:
                    row = json.loads(line)
                    key = row.get("article_id")
                    if key and key not in rows_by_id:
                        rows_by_id[key] = row
                except (json.JSONDecodeError, TypeError, AttributeError):
                    continue

    rows = sorted(
        rows_by_id.values(),
        key=lambda row: (
            row.get("gdelt_seendate_taipei", "") or "",
            row.get("region_group", "") or "",
        ),
    )
    with OUT.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)
