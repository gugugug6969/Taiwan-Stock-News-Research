"""Download monthly historical calendar slices for US and Taiwan."""
import argparse
import os
from datetime import date
import pandas as pd

from calendar_tradingeconomics import fetch_calendar

def month_ranges(start: str, end: str):
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    if a > b:
        raise ValueError("start must be <= end")
    y, m = a.year, a.month
    while (y, m) <= (b.year, b.month):
        first = date(y, m, 1)
        if m == 12:
            next_month = date(y + 1, 1, 1)
        else:
            next_month = date(y, m + 1, 1)
        left = max(a, first)
        right = min(b, date.fromordinal(next_month.toordinal() - 1))
        yield left.isoformat(), right.isoformat()
        y, m = next_month.year, next_month.month

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", default="2023-01-01")
    p.add_argument("--end", default="2026-12-22")
    p.add_argument("--countries", nargs="+", default=["united states", "taiwan"])
    p.add_argument("--out", default="data/raw/calendar_history.csv")
    args = p.parse_args()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    rows = []
    for country in args.countries:
        for start, end in month_ranges(args.start, args.end):
            print(f"Fetching {country}: {start} - {end}")
            rows.extend(fetch_calendar(country, start, end))
            pd.DataFrame(rows).drop_duplicates(
                subset=["CalendarId", "Date", "Country", "Event"], keep="last"
            ).to_csv(args.out, index=False, encoding="utf-8-sig")
    print(f"Saved {len(rows)} raw rows to {args.out}")

if __name__ == "__main__":
    main()
