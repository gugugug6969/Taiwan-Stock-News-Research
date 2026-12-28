from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path

KEYWORDS = (
    "台股", "加權指數", "台灣經濟", "006208", "富邦台50",
    "台積電", "台灣央行", "重貼現率", "金管會",
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=date.fromisoformat, required=True)
    parser.add_argument("--end", type=date.fromisoformat, required=True)
    parser.add_argument("--input", default="data/processed/news_archive.csv")
    parser.add_argument("--output", default="data/processed/strict_archive_quality_report.json")
    args = parser.parse_args()

    path = Path(args.input)
    if not path.exists():
        raise FileNotFoundError(f"Missing archive CSV: {path}")

    rows = []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"article_id", "title", "url", "matched_keywords", "gdelt_seendate_utc", "gdelt_seendate_taipei"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise RuntimeError(f"Archive CSV missing columns: {sorted(missing)}")
        rows = list(reader)

    counts = Counter()
    errors = []
    seen_ids = set()
    for index, row in enumerate(rows, start=2):
        title = row.get("title", "")
        matched = [x for x in (row.get("matched_keywords") or "").split(";") if x]
        actual = [keyword for keyword in KEYWORDS if keyword in title]
        if not actual:
            errors.append({"line": index, "error": "title_has_no_allowed_keyword"})
        if set(matched) != set(actual):
            errors.append({"line": index, "error": "matched_keywords_mismatch", "saved": matched, "actual": actual})
        for keyword in actual:
            counts[keyword] += 1
        article_id = row.get("article_id", "")
        if not article_id or article_id in seen_ids:
            errors.append({"line": index, "error": "missing_or_duplicate_article_id"})
        seen_ids.add(article_id)
        stamp = row.get("gdelt_seendate_taipei", "")
        try:
            parsed = datetime.fromisoformat(stamp)
            local_day = parsed.date()
            if not (args.start <= local_day <= args.end):
                errors.append({"line": index, "error": "timestamp_out_of_requested_range", "date": str(local_day)})
        except (TypeError, ValueError):
            errors.append({"line": index, "error": "invalid_gdelt_seendate"})

    report = {
        "requested_start": args.start.isoformat(),
        "requested_end": args.end.isoformat(),
        "input_file": str(path),
        "rows": len(rows),
        "unique_article_ids": len(seen_ids),
        "keyword_counts": dict(counts),
        "validation_errors": len(errors),
        "validation_error_examples": errors[:100],
        "timestamp_semantics": "GDELT DOC API seendate (date GDELT saw the document), not publisher-verified publication time.",
        "coverage_warning": "Daily queries returning the configured maximum of 250 may be truncated; see failures.jsonl and run_report.json.",
        "passed": len(rows) > 0 and not errors,
    }
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not report["passed"]:
        raise SystemExit("Strict archive validation failed; inspect the quality report.")


if __name__ == "__main__":
    main()
