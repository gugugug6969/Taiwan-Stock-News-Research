"""Import 006208 prices, TAIEX closes, and 006208 margin/short raw CSVs."""
from __future__ import annotations
import argparse, csv, hashlib
from datetime import datetime, timezone
from pathlib import Path
from research_db import connect

def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def rows(path):
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames or "trade_date" not in reader.fieldnames:
            raise ValueError(f"{path}: missing trade_date column")
        for row in reader:
            yield row

def number(row,key,required=False):
    raw=(row.get(key) or "").strip()
    if not raw:
        if required: raise ValueError(f"Missing required value: {key}")
        return None
    return float(raw.replace(",",""))

def validate_date(value):
    datetime.strptime(value,"%Y-%m-%d")
    return value

def import_all(db, prices_path, taiex_path, margin_path, source_name):
    conn=connect(db) if db else connect()
    now=datetime.now(timezone.utc).isoformat()
    counts={}
    try:
        if prices_path:
            p=Path(prices_path); digest=sha256(p); n=0
            for r in rows(p):
                d=validate_date(r["trade_date"].strip())
                conn.execute("""INSERT INTO etf_daily_prices
                (symbol,trade_date,open,high,low,close,volume,adjusted_close,source_name,source_url,source_file_sha,collected_at_utc)
                VALUES('006208',?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(symbol,trade_date) DO UPDATE SET open=excluded.open,high=excluded.high,low=excluded.low,
                close=excluded.close,volume=excluded.volume,adjusted_close=excluded.adjusted_close,
                source_name=excluded.source_name,source_url=excluded.source_url,source_file_sha=excluded.source_file_sha,
                collected_at_utc=excluded.collected_at_utc""",
                (d,number(r,"open"),number(r,"high"),number(r,"low"),number(r,"close",True),
                 number(r,"volume",True),number(r,"adjusted_close"),source_name,None,digest,now)); n+=1
            counts["006208_prices"]=n
        if taiex_path:
            p=Path(taiex_path); digest=sha256(p); n=0
            for r in rows(p):
                d=validate_date(r["trade_date"].strip())
                conn.execute("""INSERT INTO taiex_daily(trade_date,close,source_name,source_file_sha,collected_at_utc)
                VALUES(?,?,?,?,?) ON CONFLICT(trade_date) DO UPDATE SET close=excluded.close,
                source_name=excluded.source_name,source_file_sha=excluded.source_file_sha,collected_at_utc=excluded.collected_at_utc""",
                (d,number(r,"close",True),source_name,digest,now)); n+=1
            counts["taiex"]=n
        if margin_path:
            p=Path(margin_path); digest=sha256(p); n=0
            for r in rows(p):
                d=validate_date(r["trade_date"].strip())
                conn.execute("""INSERT INTO etf_margin_short_daily
                (symbol,trade_date,margin_balance,margin_change,short_balance,short_change,source_name,source_file_sha,collected_at_utc)
                VALUES('006208',?,?,?,?,?,?,?,?) ON CONFLICT(symbol,trade_date) DO UPDATE SET
                margin_balance=excluded.margin_balance,margin_change=excluded.margin_change,
                short_balance=excluded.short_balance,short_change=excluded.short_change,
                source_name=excluded.source_name,source_file_sha=excluded.source_file_sha,collected_at_utc=excluded.collected_at_utc""",
                (d,number(r,"margin_balance"),number(r,"margin_change"),number(r,"short_balance"),
                 number(r,"short_change"),source_name,digest,now)); n+=1
            counts["006208_margin_short"]=n

        # Import the provider's dated dividend/split events into the auditable corporate-actions table.
        actions_path = Path("data/market/006208_yahoo_corporate_actions.json")
        if actions_path.exists():
            digest = sha256(actions_path)
            actions = __import__("json").loads(actions_path.read_text(encoding="utf-8"))
            for item in actions:
                raw = __import__("json").loads(item.get("raw_json") or "{}")
                split_ratio = None
                if item.get("action_type") == "分割":
                    numerator = raw.get("numerator")
                    denominator = raw.get("denominator")
                    if numerator and denominator:
                        split_ratio = float(numerator) / float(denominator)
                cash_dividend = item.get("value") if item.get("action_type") == "除息" else None
                conn.execute("""INSERT INTO etf_corporate_actions
                (symbol,action_date,action_type,cash_dividend_per_share,split_ratio,notes,
                 source_name,source_file_sha,collected_at_utc)
                VALUES('006208',?,?,?,?,?,?,?,?)
                ON CONFLICT(symbol,action_date,action_type) DO UPDATE SET
                cash_dividend_per_share=excluded.cash_dividend_per_share,
                split_ratio=excluded.split_ratio,notes=excluded.notes,
                source_name=excluded.source_name,source_file_sha=excluded.source_file_sha,
                collected_at_utc=excluded.collected_at_utc""",
                (item["action_date"],item["action_type"],cash_dividend,split_ratio,
                 item.get("raw_json"),"Yahoo Finance chart events",digest,now))
            counts["corporate_actions"] = len(actions)
        conn.commit()
        return counts
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--db",default=None)
    ap.add_argument("--prices",default=None,help="CSV: trade_date,open,high,low,close,volume,adjusted_close")
    ap.add_argument("--taiex",default=None,help="CSV: trade_date,close")
    ap.add_argument("--margin-short",dest="margin_short",default=None,help="CSV: trade_date,margin_balance,margin_change,short_balance,short_change")
    ap.add_argument("--source-name",default="user-supplied/source export")
    a=ap.parse_args()
    if not any((a.prices,a.taiex,a.margin_short)):
        ap.error("Provide at least one CSV input.")
    print(import_all(a.db,a.prices,a.taiex,a.margin_short,a.source_name))

if __name__=="__main__":
    main()
