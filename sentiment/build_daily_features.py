"""Aggregate validated news labels into daily market/query sentiment features."""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

DEFAULT_NEWS = Path("data/raw/historical_news_raw.csv")
DEFAULT_LABELS = Path("data/sentiment/validated/sentiment_labels.csv")
DEFAULT_OUTPUT = Path("data/sentiment/features/daily_sentiment_features.csv")


def build_features(news_path: Path, labels_path: Path, output_path: Path) -> int:
    labels = {}
    with labels_path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            news_id = (row.get("news_id") or "").strip()
            if not news_id:
                continue
            if news_id in labels:
                raise ValueError(f"Duplicate label for news_id={news_id}")
            score = int(row["sentiment_score"])
            if score not in (-1, 0, 1):
                raise ValueError(f"Invalid sentiment score for {news_id}")
            labels[news_id] = score

    groups = defaultdict(lambda: {"n_news": 0, "positive": 0, "neutral": 0, "negative": 0, "score_sum": 0})
    matched = set()
    with news_path.open("r", encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            news_id = (row.get("news_id") or "").strip()
            if news_id not in labels:
                continue
            stamp = (row.get("published_at_taipei") or "").strip()
            day = stamp[:10]
            if len(day) != 10:
                continue
            market = (row.get("market") or "UNKNOWN").strip().upper()
            query_id = (row.get("query_id") or "UNCLASSIFIED").strip()
            group = groups[(day, market, query_id)]
            score = labels[news_id]
            group["n_news"] += 1
            group["score_sum"] += score
            group[{1: "positive", 0: "neutral", -1: "negative"}[score]] += 1
            matched.add(news_id)

    fields = ["date_taipei", "market", "query_id", "n_news", "n_positive", "n_neutral",
              "n_negative", "sentiment_mean", "sentiment_net", "positive_share",
              "neutral_share", "negative_share"]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for (day, market, query_id), values in sorted(groups.items()):
            n = values["n_news"]
            writer.writerow({
                "date_taipei": day, "market": market, "query_id": query_id,
                "n_news": n, "n_positive": values["positive"],
                "n_neutral": values["neutral"], "n_negative": values["negative"],
                "sentiment_mean": f"{values['score_sum'] / n:.8f}",
                "sentiment_net": f"{(values['positive'] - values['negative']) / n:.8f}",
                "positive_share": f"{values['positive'] / n:.8f}",
                "neutral_share": f"{values['neutral'] / n:.8f}",
                "negative_share": f"{values['negative'] / n:.8f}",
            })
    print(f"Matched labeled news: {len(matched)} / {len(labels)}")
    if len(matched) != len(labels):
        print(f"[NOTICE] {len(labels) - len(matched)} labels did not match news rows or had no Taipei date.")
    return len(groups)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--news", type=Path, default=DEFAULT_NEWS)
    parser.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    count = build_features(args.news, args.labels, args.output)
    print(f"[OK] Wrote {count} daily market/query feature rows to {args.output}")


if __name__ == "__main__":
    main()
