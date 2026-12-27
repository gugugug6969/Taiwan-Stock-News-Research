from __future__ import annotations

import argparse
import calendar
import csv
import html
import json
import math
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from google.cloud import bigquery

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "gkg_search_groups.json"

# Keep the strict-keyword dataset separate from the earlier broad candidate run.
DB_PATH = ROOT / "data" / "processed" / "gkg_keyword_only.sqlite3"
CSV_PATH = ROOT / "data" / "processed" / "gkg_keyword_only.csv"
REPORT_PATH = ROOT / "data" / "processed" / "gkg_keyword_only_report.json"

ALLOWED_KEYWORDS = (
    "加權指數",
    "台股",
    "台灣經濟",
    "006208",
    "富邦台50",
    "台積電",
    "台灣央行",
    "重貼現率",
    "金管會",
)

DATE_NOTE = (
    "GKG 2.1 DATE is the publication date/time of the source document according to "
    "the GDELT codebook; it is not independently verified against the publisher page."
)
PRECISE_TIME_NOTE = (
    "PAGE_PRECISEPUBTIMESTAMP is GDELT's extracted high-precision publication timestamp "
    "when available; GDELT reports that it converts the outlet-local time to UTC."
)

CREATE_TITLE_FUNCTION = r"""
CREATE TEMP FUNCTION title_unescape(value STRING)
RETURNS STRING
LANGUAGE js AS r'''
  if (value === null) return null;
  const decode = (whole, digits, radix) => {
    const point = parseInt(digits, radix);
    if (!Number.isFinite(point) || point < 0 || point > 0x10FFFF) return whole;
    try { return String.fromCodePoint(point); } catch (_) { return whole; }
  };
  return value
    .replace(/&#x([0-9a-fA-F]+);/g, (m, d) => decode(m, d, 16))
    .replace(/&#([0-9]+);/g, (m, d) => decode(m, d, 10))
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>');
''';
"""


def sql_string(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def load_keywords() -> list[str]:
    with CONFIG.open("r", encoding="utf-8") as handle:
        keywords = json.load(handle)

    if not isinstance(keywords, list) or not all(isinstance(x, str) for x in keywords):
        raise ValueError("GKG keyword config must be a JSON array of strings")
    if len(keywords) != len(set(keywords)):
        raise ValueError("Duplicate keywords are not allowed")
    if set(keywords) != set(ALLOWED_KEYWORDS):
        raise ValueError(
            "The keyword list must contain exactly these 9 terms: "
            + "、".join(ALLOWED_KEYWORDS)
        )
    return keywords


def build_sql(keywords: list[str]) -> str:
    if set(keywords) != set(ALLOWED_KEYWORDS):
        raise ValueError("SQL generation blocked: unexpected keyword list")

    keyword_array = ",\n      ".join(sql_string(keyword) for keyword in keywords)
    return CREATE_TITLE_FUNCTION + f"""
WITH extracted AS (
  SELECT
    CAST(DATE AS STRING) AS gkg_date_raw,
    REGEXP_EXTRACT(
      Extras,
      r'<PAGE_PRECISEPUBTIMESTAMP>(.*?)</PAGE_PRECISEPUBTIMESTAMP>'
    ) AS page_precise_pub_raw,
    SourceCommonName AS source_domain,
    DocumentIdentifier AS url,
    title_unescape(REGEXP_EXTRACT(Extras, r'<PAGE_TITLE>(.*?)</PAGE_TITLE>')) AS title,
    V2Tone AS tone_raw
  FROM \`gdelt-bq.gdeltv2.gkg_partitioned\`
  WHERE _PARTITIONTIME >= TIMESTAMP(@start_date)
    AND _PARTITIONTIME < TIMESTAMP(@end_date_exclusive)
    AND Extras LIKE '%<PAGE_TITLE>%'
    AND DocumentIdentifier IS NOT NULL
),
matched AS (
  SELECT
    gkg_date_raw,
    SAFE.PARSE_TIMESTAMP('%Y%m%d%H%M%S', gkg_date_raw) AS gkg_date_utc,
    SAFE.PARSE_TIMESTAMP('%Y%m%d%H%M%S', page_precise_pub_raw)
      AS page_precise_published_at_utc,
    source_domain,
    url,
    title,
    tone_raw,
    ARRAY(
      SELECT keyword
      FROM UNNEST([
      {keyword_array}
      ]) AS keyword
      WHERE STRPOS(IFNULL(title, ''), keyword) > 0
      ORDER BY keyword
    ) AS matched_keywords
  FROM extracted
  WHERE title IS NOT NULL AND LENGTH(TRIM(title)) > 0
)
SELECT
  gkg_date_raw,
  gkg_date_utc,
  page_precise_published_at_utc,
  COALESCE(page_precise_published_at_utc, gkg_date_utc)
    AS best_available_published_at_utc,
  CASE
    WHEN page_precise_published_at_utc IS NOT NULL THEN 'PAGE_PRECISEPUBTIMESTAMP'
    WHEN gkg_date_utc IS NOT NULL THEN 'GKG_DATE'
    ELSE 'UNKNOWN'
  END AS publication_time_source,
  source_domain,
  title,
  url,
  ARRAY_TO_STRING(matched_keywords, ';') AS matched_keywords,
  'TAIWAN' AS region_group,
  tone_raw
FROM matched
WHERE ARRAY_LENGTH(matched_keywords) > 0
QUALIFY ROW_NUMBER() OVER (
  PARTITION BY LOWER(url)
  ORDER BY gkg_date_raw
) = 1
ORDER BY gkg_date_raw, url
"""


def month_windows(start: date, end: date) -> Iterable[tuple[date, date]]:
    current = start
    while current <= end:
        last_day = calendar.monthrange(current.year, current.month)[1]
        month_end = min(date(current.year, current.month, last_day), end)
        yield current, month_end
        current = month_end + timedelta(days=1)


def make_job_config(
    start: date,
    end: date,
    maximum_bytes_billed: int,
    dry_run: bool = False,
) -> bigquery.QueryJobConfig:
    return bigquery.QueryJobConfig(
        use_legacy_sql=False,
        dry_run=dry_run,
        use_query_cache=False if dry_run else True,
        maximum_bytes_billed=maximum_bytes_billed,
        query_parameters=[
            bigquery.ScalarQueryParameter("start_date", "DATE", start.isoformat()),
            bigquery.ScalarQueryParameter(
                "end_date_exclusive", "DATE", (end + timedelta(days=1)).isoformat()
            ),
        ],
    )


def init_db(connection: sqlite3.Connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS articles (
          url_key TEXT PRIMARY KEY,
          gkg_date_raw TEXT NOT NULL,
          gkg_date_utc TEXT,
          page_precise_published_at_utc TEXT,
          best_available_published_at_utc TEXT,
          publication_time_source TEXT,
          source_domain TEXT,
          title TEXT NOT NULL,
          url TEXT NOT NULL,
          matched_keywords TEXT NOT NULL,
          region_group TEXT NOT NULL,
          tone_raw TEXT,
          date_field_note TEXT NOT NULL,
          precise_time_note TEXT NOT NULL
        )
        """
    )
    connection.commit()


def row_to_values(row) -> tuple:
    url = str(row["url"] or "").strip()
    title = html.unescape(str(row["title"] or "")).strip()
    key = url.lower() if url else f"{title}|{row['gkg_date_raw']}"

    def iso(value):
        return value.isoformat() if hasattr(value, "isoformat") else str(value or "")

    return (
        key,
        str(row["gkg_date_raw"]),
        iso(row["gkg_date_utc"]),
        iso(row["page_precise_published_at_utc"]),
        iso(row["best_available_published_at_utc"]),
        str(row["publication_time_source"] or "UNKNOWN"),
        str(row["source_domain"] or ""),
        title,
        url,
        str(row["matched_keywords"] or ""),
        str(row["region_group"] or "TAIWAN"),
        str(row["tone_raw"] or ""),
        DATE_NOTE,
        PRECISE_TIME_NOTE,
    )


def export_csv(connection: sqlite3.Connection) -> tuple[int, dict]:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    columns = [
        "gkg_date_raw",
        "gkg_date_utc",
        "page_precise_published_at_utc",
        "best_available_published_at_utc",
        "publication_time_source",
        "source_domain",
        "title",
        "url",
        "matched_keywords",
        "region_group",
        "tone_raw",
        "date_field_note",
        "precise_time_note",
    ]
    cursor = connection.execute(
        "SELECT " + ", ".join(columns) +
        " FROM articles ORDER BY best_available_published_at_utc, url"
    )
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        count = 0
        for row in cursor:
            writer.writerow(row)
            count += 1

    keyword_counts = {}
    for keyword in ALLOWED_KEYWORDS:
        needle = ";" + keyword + ";"
        keyword_counts[keyword] = connection.execute(
            "SELECT COUNT(*) FROM articles "
            "WHERE INSTR(';' || matched_keywords || ';', ?) > 0",
            (needle,),
        ).fetchone()[0]

    time_coverage = {
        "page_precise_timestamp_rows": connection.execute(
            "SELECT COUNT(*) FROM articles WHERE publication_time_source = 'PAGE_PRECISEPUBTIMESTAMP'"
        ).fetchone()[0],
        "gkg_date_fallback_rows": connection.execute(
            "SELECT COUNT(*) FROM articles WHERE publication_time_source = 'GKG_DATE'"
        ).fetchone()[0],
        "unknown_publication_time_rows": connection.execute(
            "SELECT COUNT(*) FROM articles WHERE publication_time_source = 'UNKNOWN'"
        ).fetchone()[0],
    }
    return count, {"keyword_counts": keyword_counts, **time_coverage}


def run(args: argparse.Namespace) -> dict:
    if args.end < args.start:
        raise ValueError("--end must not be earlier than --start")
    if not args.project_id.strip():
        raise ValueError("A Google Cloud project ID is required")
    if not math.isfinite(args.max_bytes_billed_gib) or args.max_bytes_billed_gib <= 0:
        raise ValueError("--max-bytes-billed-gib must be greater than zero")

    keywords = load_keywords()
    sql = build_sql(keywords)
    client = bigquery.Client(project=args.project_id)
    windows = list(month_windows(args.start, args.end))
    budget_bytes = int(args.max_bytes_billed_gib * (1024 ** 3))

    # Dry-run every date window before executing any data query.
    estimates = []
    total_estimate = 0
    for window_start, window_end in windows:
        config = make_job_config(window_start, window_end, budget_bytes, dry_run=True)
        job = client.query(sql, job_config=config)
        processed = int(job.total_bytes_processed or 0)
        estimates.append({
            "start": window_start.isoformat(),
            "end": window_end.isoformat(),
            "estimated_bytes": processed,
            "estimated_gib": round(processed / (1024 ** 3), 3),
        })
        total_estimate += processed

    total_gib = total_estimate / (1024 ** 3)
    if total_estimate > budget_bytes:
        raise RuntimeError(
            f"Safety stop: dry-run estimates {total_gib:.2f} GiB, "
            f"above your {args.max_bytes_billed_gib:.2f} GiB total limit. "
            "No data query was executed. Reduce the date range or review the budget."
        )

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    inserted = 0
    queried = []
    with sqlite3.connect(DB_PATH) as connection:
        init_db(connection)
        for (window_start, window_end), estimate in zip(windows, estimates):
            config = make_job_config(window_start, window_end, budget_bytes)
            query_job = client.query(sql, job_config=config)
            result = query_job.result(page_size=5000)
            rows_returned = int(result.total_rows or 0)
            window_inserted = 0

            for row in result:
                values = row_to_values(row)
                cursor = connection.execute(
                    """
                    INSERT OR IGNORE INTO articles (
                      url_key, gkg_date_raw, gkg_date_utc, page_precise_published_at_utc,
                      best_available_published_at_utc, publication_time_source,
                      source_domain, title, url, matched_keywords, region_group, tone_raw,
                      date_field_note, precise_time_note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    values,
                )
                if cursor.rowcount:
                    window_inserted += 1
                    inserted += 1
                if inserted and inserted % 1000 == 0:
                    connection.commit()

            connection.commit()
            queried.append({
                "start": window_start.isoformat(),
                "end": window_end.isoformat(),
                "job_id": query_job.job_id,
                "bytes_processed": int(query_job.total_bytes_processed or 0),
                "rows_returned": rows_returned,
                "new_unique_rows": window_inserted,
            })

        total_rows, quality_counts = export_csv(connection)

    report = {
        "source": "GDELT GKG 2.0/2.1 BigQuery public dataset",
        "table": "gdelt-bq.gdeltv2.gkg_partitioned",
        "start": args.start.isoformat(),
        "end": args.end.isoformat(),
        "keywords_only": list(keywords),
        "matching_rule": "A record is included only when its decoded PAGE_TITLE contains at least one exact keyword string.",
        "entity_matching": False,
        "english_synonyms": False,
        "query_windows": estimates,
        "estimated_total_gib": round(total_gib, 3),
        "max_total_query_budget_gib": args.max_bytes_billed_gib,
        "new_unique_rows_this_run": inserted,
        "total_unique_rows_in_database": total_rows,
        "quality_counts": quality_counts,
        "query_jobs": queried,
        "date_semantics": DATE_NOTE,
        "precise_time_semantics": PRECISE_TIME_NOTE,
        "notes": [
            "Only the nine user-specified Traditional Chinese/numeric title strings are used.",
            "No V2Persons or V2Organizations entity match is used to include an article.",
            "No English synonyms or additional company names are added.",
            "The strict-keyword dataset is stored separately from the earlier broad GKG candidate database.",
            "GKG includes PAGE_TITLE for records processed since September 2019.",
            "Non-ASCII title characters are HTML entity encoded in the source and decoded before matching.",
            "PAGE_PRECISEPUBTIMESTAMP is used when present; otherwise GKG DATE is used as the best available time.",
            "Source-derived timestamps should be spot-checked against publisher pages for thesis-grade precision.",
            "GKG is not guaranteed to be a complete archive of Taiwan financial news."
        ],
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
    }
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Strict keyword-only GDELT GKG historical title backfill"
    )
    parser.add_argument("--project-id", required=True, help="Your Google Cloud project ID")
    parser.add_argument("--start", type=date.fromisoformat, default=date(2023, 1, 1))
    parser.add_argument("--end", type=date.fromisoformat, default=date(2023, 1, 3))
    parser.add_argument(
        "--max-bytes-billed-gib",
        type=float,
        default=800.0,
        help="Total dry-run query scan budget across all date windows (GiB)",
    )
    return parser.parse_args()


if __name__ == "__main__":
    try:
        result = run(parse_args())
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
