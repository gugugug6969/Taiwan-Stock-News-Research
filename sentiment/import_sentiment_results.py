"""Validate and append one ChatGPT result CSV against its exact input batch."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_OUTPUT = Path("data/sentiment/validated/sentiment_labels.csv")
EXPECTED_FIELDS = ["news_id", "sentiment", "sentiment_score", "rationale"]
SCORE_MAP = {"Positive": "1", "Neutral": "0", "Negative": "-1"}


def read_csv(path: Path, required_fields: list[str] | None = None) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames:
            raise ValueError(f"{path}: empty CSV")
        missing = set(required_fields or EXPECTED_FIELDS) - set(reader.fieldnames)
        if missing:
            raise ValueError(f"{path}: missing columns: {sorted(missing)}")
        return list(reader)


def import_results(batch_path: Path, result_path: Path, output_path: Path) -> int:
    batch_rows = read_csv(batch_path, ["news_id"])
    expected = {row["news_id"].strip() for row in batch_rows if row.get("news_id", "").strip()}
    if len(expected) != len(batch_rows):
        raise ValueError("Input batch contains blank or duplicate news_id values")
    result_rows = read_csv(result_path)
    actual = [row.get("news_id", "").strip() for row in result_rows]
    if any(not value for value in actual):
        raise ValueError("Result contains a blank news_id")
    if len(actual) != len(set(actual)):
        raise ValueError("Result contains duplicate news_id values")
    unknown = set(actual) - expected
    missing = expected - set(actual)
    if unknown or missing:
        raise ValueError(
            f"Batch/result mismatch: missing={len(missing)}, unknown={len(unknown)}; "
            "do not import partial or mixed batches"
        )

    normalized = []
    for row in result_rows:
        label = (row.get("sentiment") or "").strip()
        score = (row.get("sentiment_score") or "").strip()
        if label not in SCORE_MAP or score != SCORE_MAP[label]:
            raise ValueError(f"Invalid label/score for {row['news_id']}: {label!r}/{score!r}")
        normalized.append({
            "news_id": row["news_id"].strip(),
            "sentiment": label,
            "sentiment_score": score,
            "rationale": (row.get("rationale") or "").strip(),
            "batch_file": batch_path.name,
            "prompt_version": "1.0",
            "imported_at_utc": datetime.now(timezone.utc).isoformat(),
        })

    output_path.parent.mkdir(parents=True, exist_ok=True)
    existing = set()
    if output_path.exists():
        with output_path.open("r", encoding="utf-8-sig", newline="") as stream:
            existing = {row.get("news_id", "").strip() for row in csv.DictReader(stream)}
    overlap = existing.intersection(expected)
    if overlap:
        raise ValueError(f"{len(overlap)} news_id already exist in output; refusing duplicate import")

    fields = ["news_id", "sentiment", "sentiment_score", "rationale",
              "batch_file", "prompt_version", "imported_at_utc"]
    write_header = not output_path.exists() or output_path.stat().st_size == 0
    with output_path.open("a", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        if write_header:
            writer.writeheader()
        writer.writerows(normalized)
    return len(normalized)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch", required=True, type=Path)
    parser.add_argument("--result", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    count = import_results(args.batch, args.result, args.output)
    print(f"[OK] Imported and validated {count} labels into {args.output}")


if __name__ == "__main__":
    main()
