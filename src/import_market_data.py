"""Import the Taiwan VIX candidate series into the research SQLite database."""
from __future__ import annotations
import argparse, csv
from datetime import datetime, timezone
from pathlib import Path
from research_db import connect

SOURCE_NAME = "wenchiehlee-money/VIX (community historical compilation)"
SOURCE_URL = "https://github.com/wenchiehlee-money/VIX/blob/main/taiwan_vix_historical.csv"
INDEX_CODE = "TAIWAN_VIX"

def import_taiwan_vix(csv_path: Path, db_path: Path | None = None) -> int:
    now = datetime.now(timezone.utc).isoformat()
    conn = connect(db_path) if db_path else connect()
    inserted = 0
    seen = set()
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            required = {"trade_date", "index_code", "close_value"}
            if not required.issubset(reader.fieldnames or []):
                raise ValueError(f"CSV must contain columns: {sorted(required)}")
            for row in reader:
                date = row["trade_date"].strip()
                code = row["index_code"].strip()
                value = float(row["close_value"])
                datetime.strptime(date, "%Y-%m-%d")
                if code != INDEX_CODE:
                    raise ValueError(f"Unexpected index_code: {code}")
                if value <= 0:
                    raise ValueError(f"Non-positive VIX value on {date}")
                if date in seen:
                    raise ValueError(f"Duplicate trade_date: {date}")
                seen.add(date)
                conn.execute("""
                    INSERT INTO market_index_daily
                    (index_code,trade_date,close_value,source_name,source_url,
                     verification_status,collected_at_utc)
                    VALUES(?,?,?,?,?,'candidate_unverified',?)
                    ON CONFLICT(index_code,trade_date) DO UPDATE SET
                      close_value=excluded.close_value,
                      source_name=excluded.source_name,
                      source_url=excluded.source_url,
                      verification_status='candidate_unverified',
                      collected_at_utc=excluded.collected_at_utc
                """, (code,date,value,SOURCE_NAME,SOURCE_URL,now))
                inserted += 1
        conn.commit()
        return inserted
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", type=Path, default=Path("data/market/taiwan_vix_daily.csv"))
    parser.add_argument("--db", type=Path, default=None)
    args = parser.parse_args()
    count = import_taiwan_vix(args.csv, args.db)
    print(f"Imported/updated {count} {INDEX_CODE} daily rows (candidate_unverified).")
