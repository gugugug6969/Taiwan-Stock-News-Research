import argparse
import os
from datetime import datetime, timezone

import pandas as pd

from config import FEED_QUERIES, OUTPUT_DIR
from news_crawler import fetch_google_news

def main():
    parser = argparse.ArgumentParser(description="Taiwan stock research news RSS crawler")
    parser.add_argument("--mode", choices=["sample"], default="sample")
    parser.add_argument("--days", type=int, default=7)
    args = parser.parse_args()
    if args.days < 1 or args.days > 30:
        raise SystemExit("--days must be between 1 and 30 for this RSS MVP")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    all_rows, errors = [], []
    for item in FEED_QUERIES:
        try:
            rows = fetch_google_news(item, days=args.days)
            all_rows.extend(rows)
            print(f"[OK] {item.market}/{item.category}: {len(rows)} rows")
        except Exception as exc:
            errors.append({"market": item.market, "category": item.category,
                           "query": item.query, "error": repr(exc),
                           "failed_at": datetime.now(timezone.utc).isoformat()})
            print(f"[ERROR] {item.market}/{item.category}: {exc}")

    if all_rows:
        df = pd.DataFrame(all_rows).drop_duplicates(subset=["news_id"])
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(OUTPUT_DIR, f"news_rss_{stamp}.csv")
        df.to_csv(path, index=False, encoding="utf-8-sig")
        print(f"Saved {len(df)} unique rows -> {path}")
    else:
        print("No news rows collected.")

    if errors:
        pd.DataFrame(errors).to_csv(os.path.join(OUTPUT_DIR, "crawler_errors.csv"),
                                    index=False, encoding="utf-8-sig")
        print(f"Errors: {len(errors)}")

if __name__ == "__main__":
    main()
