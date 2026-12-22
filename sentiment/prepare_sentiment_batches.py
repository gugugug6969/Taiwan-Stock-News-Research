"""Prepare reproducible CSV batches for manual ChatGPT web labeling."""
from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

DEFAULT_INPUT = Path("data/raw/historical_news_raw.csv")
DEFAULT_OUTPUT = Path("data/sentiment/batches")
FIELDS = [
    "news_id", "market", "query_id", "published_at_taipei",
    "title", "summary", "content", "analysis_text", "url",
]


def _year(row: dict[str, str]) -> str:
    stamp = (row.get("published_at_taipei") or row.get("published_at_utc") or "").strip()
    try:
        return str(datetime.fromisoformat(stamp.replace("Z", "+00:00")).year)
    except (ValueError, TypeError):
        return "UNDATED"


def _analysis_text(row: dict[str, str]) -> str:
    for key in ("content", "summary", "title"):
        value = (row.get(key) or "").strip()
        if value:
            return value
    return ""


def prepare(input_path: Path, output_dir: Path, batch_size: int,
            start: str | None = None, end: str | None = None) -> dict:
    if batch_size < 1:
        raise ValueError("batch_size must be >= 1")
    groups: dict[tuple[str, str], list[dict[str, str]]] = defaultdict(list)
    skipped = []
    seen = set()
    with input_path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "news_id" not in reader.fieldnames:
            raise ValueError("Input CSV must contain a news_id column")
        for row in reader:
            news_id = (row.get("news_id") or "").strip()
            if not news_id:
                skipped.append({"news_id": "", "reason": "missing_news_id"})
                continue
            if news_id in seen:
                continue
            seen.add(news_id)
            stamp = (row.get("published_at_taipei") or row.get("published_at_utc") or "").strip()
            day = stamp[:10] if len(stamp) >= 10 else ""
            if start and day and day < start:
                continue
            if end and day and day > end:
                continue
            text = _analysis_text(row)
            if not text:
                skipped.append({"news_id": news_id, "reason": "no_title_summary_or_content"})
                continue
            market = (row.get("market") or "UNKNOWN").strip().upper()
            record = {key: (row.get(key) or "").strip() for key in FIELDS if key != "analysis_text"}
            record["news_id"] = news_id
            record["market"] = market
            record["analysis_text"] = text
            groups[(market, _year(row))].append(record)

    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for (market, year), rows in sorted(groups.items()):
        rows.sort(key=lambda item: (item["published_at_taipei"], item["news_id"]))
        for offset in range(0, len(rows), batch_size):
            batch_no = offset // batch_size + 1
            path = output_dir / f"{market}_{year}_batch_{batch_no:04d}.csv"
            with path.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=FIELDS)
                writer.writeheader()
                writer.writerows(rows[offset:offset + batch_size])
            written.append({"file": str(path), "rows": len(rows[offset:offset + batch_size])})

    skipped_path = output_dir / "skipped_news.csv"
    with skipped_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["news_id", "reason"])
        writer.writeheader()
        writer.writerows(skipped)
    return {"unique_news": len(seen), "batches": written, "skipped": len(skipped),
            "skipped_file": str(skipped_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--batch-size", type=int, default=25)
    parser.add_argument("--start", help="Optional inclusive publication date YYYY-MM-DD")
    parser.add_argument("--end", help="Optional inclusive publication date YYYY-MM-DD")
    args = parser.parse_args()
    result = prepare(args.input, args.output_dir, args.batch_size, args.start, args.end)
    print(f"Unique source IDs: {result['unique_news']}")
    print(f"Batches written: {len(result['batches'])}; skipped: {result['skipped']}")
    for batch in result["batches"]:
        print(f"[OK] {batch['file']}: {batch['rows']} rows")
    print(f"Skipped report: {result['skipped_file']}")


if __name__ == "__main__":
    main()
