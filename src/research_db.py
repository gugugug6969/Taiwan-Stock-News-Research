"""SQLite persistence layer. Raw source data and sentiment annotations stay separate."""
from __future__ import annotations
import hashlib, json, sqlite3, uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / "data" / "research.sqlite3"
SCHEMA = ROOT / "database" / "schema.sql"
SENTIMENT = ROOT / "config" / "sentiment_scale.json"

def utc_now():
    return datetime.now(timezone.utc).isoformat()

def connect(db_path=DEFAULT_DB):
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA.read_text(encoding="utf-8"))
    return conn

def sentiment_map():
    return json.loads(SENTIMENT.read_text(encoding="utf-8"))["labels"]

def stable_id(*parts):
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()

def add_source(conn, source_id, source_name, market_track, source_type, base_url,
               timestamp_policy="", notes=""):
    if market_track not in {"A","B"}:
        raise ValueError("market_track must be A or B")
    conn.execute("""INSERT INTO sources(source_id,source_name,market_track,source_type,base_url,timestamp_policy,notes)
    VALUES(?,?,?,?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET source_name=excluded.source_name,
    market_track=excluded.market_track,source_type=excluded.source_type,base_url=excluded.base_url,
    timestamp_policy=excluded.timestamp_policy,notes=excluded.notes""",
    (source_id,source_name,market_track,source_type,base_url,timestamp_policy,notes))

def add_news(conn, item):
    required=("source_id","market_track","title","article_url","collected_at_utc")
    missing=[k for k in required if not item.get(k)]
    if missing: raise ValueError("missing required fields: "+", ".join(missing))
    if item["market_track"] not in {"A","B"}: raise ValueError("market_track must be A or B")
    keys=("record_id","source_id","source_item_id","market_track","title","summary","article_url",
          "source_published_raw","published_at_source","published_at_utc","published_at_taipei",
          "available_at_utc","collected_at_utc","collection_run_id","raw_response_path",
          "raw_response_sha256","adapter_version","eligibility_status","eligibility_reason",
          "duplicate_cluster_id","canonical_record_id","timestamp_quality")
    record_id=item.get("record_id") or stable_id(item["source_id"],item.get("source_item_id") or item["article_url"])
    values=[record_id]+[item.get(k) for k in keys[1:]]
    conn.execute("INSERT OR IGNORE INTO news_items ("+",".join(keys)+") VALUES ("+
                 ",".join("?" for _ in keys)+")",values)
    return record_id

def annotate_sentiment(conn, record_id, label, rationale, analyst_type, analyst_version,
                       prompt_version, input_text):
    mapping=sentiment_map()
    if label not in mapping: raise ValueError("invalid sentiment label: "+label)
    conn.execute("UPDATE sentiment_annotations SET is_current=0 WHERE record_id=? AND is_current=1",(record_id,))
    annotation_id=str(uuid.uuid4())
    conn.execute("""INSERT INTO sentiment_annotations
    (annotation_id,record_id,sentiment_label,sentiment_score,rationale,analyst_type,analyst_version,
     prompt_version,input_sha256,analyzed_at_utc,is_current) VALUES(?,?,?,?,?,?,?,?,?,?,1)""",
    (annotation_id,record_id,label,mapping[label],rationale,analyst_type,analyst_version,prompt_version,
     hashlib.sha256(input_text.encode("utf-8")).hexdigest(),utc_now()))
    return annotation_id

def summarize_track(conn, trade_date, market_track, window_start_taipei, window_end_taipei):
    if market_track not in {"A","B"}: raise ValueError("market_track must be A or B")
    rows=conn.execute("""SELECT s.sentiment_label,s.sentiment_score FROM news_items n
    JOIN sentiment_annotations s ON s.record_id=n.record_id AND s.is_current=1
    WHERE n.market_track=? AND n.eligibility_status='eligible'
    AND n.published_at_taipei>=? AND n.published_at_taipei<?
    ORDER BY n.published_at_taipei""",(market_track,window_start_taipei,window_end_taipei)).fetchall()
    counts={"多":0,"中偏多":0,"中":0,"中偏空":0,"空":0}
    for row in rows: counts[row["sentiment_label"]]+=1
    n=len(rows); total=sum(r["sentiment_score"] for r in rows) if n else None
    mean=total/n if n else None
    status="has_news" if n else "no_eligible_news"
    conn.execute("""INSERT INTO daily_track_summaries
    (trade_date,market_track,window_start_taipei,window_end_taipei,eligible_news_count,bullish_count,
    slightly_bullish_count,neutral_count,slightly_bearish_count,bearish_count,sentiment_sum,
    sentiment_mean,summary_status,generated_at_utc) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)
    ON CONFLICT(trade_date,market_track) DO UPDATE SET
    window_start_taipei=excluded.window_start_taipei,window_end_taipei=excluded.window_end_taipei,
    eligible_news_count=excluded.eligible_news_count,bullish_count=excluded.bullish_count,
    slightly_bullish_count=excluded.slightly_bullish_count,neutral_count=excluded.neutral_count,
    slightly_bearish_count=excluded.slightly_bearish_count,bearish_count=excluded.bearish_count,
    sentiment_sum=excluded.sentiment_sum,sentiment_mean=excluded.sentiment_mean,
    summary_status=excluded.summary_status,generated_at_utc=excluded.generated_at_utc""",
    (trade_date,market_track,window_start_taipei,window_end_taipei,n,counts["多"],counts["中偏多"],
     counts["中"],counts["中偏空"],counts["空"],total,mean,status,utc_now()))
    return {"trade_date":trade_date,"market_track":market_track,"eligible_news_count":n,
            "counts":counts,"sentiment_sum":total,"sentiment_mean":mean,"summary_status":status}
