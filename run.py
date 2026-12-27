from __future__ import annotations
import argparse
import json
from datetime import date
from pathlib import Path
from news_archive.pipeline import run_backfill

def main():
    parser = argparse.ArgumentParser(description="Historical Taiwan/US financial news backfill")
    parser.add_argument("--start", default="2023-01-01")
    parser.add_argument("--end", default="2023-06-30")
    parser.add_argument("--max-articles-per-query-day", type=int, default=250)
    parser.add_argument("--skip-full-text", action="store_true")
    args = parser.parse_args()
    groups = json.loads(Path("config/search_groups.json").read_text(encoding="utf-8"))
    result = run_backfill(date.fromisoformat(args.start), date.fromisoformat(args.end), groups,
                          args.max_articles_per_query_day, not args.skip_full_text)
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
