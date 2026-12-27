from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "processed" / "gkg_keyword_only.csv"
OUT_DIR = ROOT / "data" / "processed"
MAX_TIMESTAMP_GAP_HOURS = 24

REVIEW_STATUSES = [
    "直接相關：台股／006208／台積電權值股／市場結構",
    "間接相關：台灣總經／金融監理／政策",
    "僅提及關鍵字：非投資資訊",
    "不相關",
    "待人工判斷",
]


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    value = value.strip()
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def normalize_title(value: str) -> str:
    # Only normalize whitespace and Unicode compatibility; do not remove meaning-bearing words.
    import unicodedata
    value = unicodedata.normalize("NFKC", value or "").casefold()
    return re.sub(r"\s+", "", value)


def stable_group_id(normalized: str) -> str:
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:16]


def validate_row(row: dict) -> dict:
    gkg = parse_time(row.get("gkg_date_utc"))
    page = parse_time(row.get("page_precise_published_at_utc"))
    gap_hours = abs((page - gkg).total_seconds()) / 3600 if page and gkg else None

    if page and gkg and gap_hours <= MAX_TIMESTAMP_GAP_HOURS:
        validated, source, status, reason = (
            page, "PAGE_PRECISEPUBTIMESTAMP", "PAGE_TIMESTAMP_WITHIN_24H",
            "PAGE 精確時間與 GKG DATE 相差不超過 24 小時；仍屬 GDELT 擷取時間，非獨立核實。"
        )
    elif page and gkg and gap_hours > MAX_TIMESTAMP_GAP_HOURS:
        validated, source, status, reason = (
            gkg, "GKG_DATE", "PAGE_TIMESTAMP_ANOMALY_FALLBACK_GKG",
            f"PAGE 時間與 GKG DATE 相差 {gap_hours:.1f} 小時，超過 24 小時；不採用 PAGE 時間。"
        )
    elif page and not gkg:
        validated, source, status, reason = (
            page, "PAGE_PRECISEPUBTIMESTAMP", "PAGE_TIMESTAMP_NO_GKG_COMPARISON",
            "缺少可比較的 GKG DATE；保留 PAGE 時間但標記未能交叉檢查。"
        )
    elif gkg:
        validated, source, status, reason = (
            gkg, "GKG_DATE", "GKG_DATE_FALLBACK",
            "沒有可用 PAGE 精確時間，採用 GDELT GKG DATE。"
        )
    else:
        validated, source, status, reason = (
            None, "UNKNOWN", "UNKNOWN_TIME",
            "PAGE 與 GKG 時間皆無法解析；不可自行補值。"
        )

    result = dict(row)
    result["timestamp_gap_hours"] = round(gap_hours, 2) if gap_hours is not None else ""
    result["timestamp_validation_status"] = status
    result["timestamp_anomaly_reason"] = reason
    result["validated_published_at_utc"] = validated.isoformat() if validated else ""
    result["validated_time_source"] = source
    result["keep_for_analysis"] = "true" if status in {"PAGE_TIMESTAMP_WITHIN_24H", "PAGE_TIMESTAMP_NO_GKG_COMPARISON", "GKG_DATE_FALLBACK"} else "false"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate GKG timestamps and create separate dedup/relevance layers.")
    parser.add_argument("--input", default=str(DEFAULT_INPUT))
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"找不到輸入 CSV：{input_path}")

    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = [dict(row) for row in reader]
        original_fields = list(reader.fieldnames or [])

    if not rows:
        raise RuntimeError("輸入 CSV 沒有資料；停止產生空白品質報告。")

    validated_rows = [validate_row(row) for row in rows]

    # Exact normalized-title groups are a review aid only. No raw row is deleted.
    groups: dict[str, list[int]] = {}
    for index, row in enumerate(validated_rows):
        normalized = normalize_title(row.get("title", ""))
        group_id = stable_group_id(normalized) if normalized else f"empty-{index}"
        row["normalized_title"] = normalized
        row["title_duplicate_group_id"] = group_id
        groups.setdefault(group_id, []).append(index)

    for indices in groups.values():
        # Deterministic representative: earliest validated timestamp, then URL.
        def sort_key(i: int):
            row = validated_rows[i]
            return (row.get("validated_published_at_utc") or "9999", row.get("url") or "")
        canonical = min(indices, key=sort_key)
        for i in indices:
            validated_rows[i]["title_duplicate_count"] = len(indices)
            validated_rows[i]["is_canonical_title_record"] = "true" if i == canonical else "false"

    # Strict gate: only rows with a usable timestamp and no detected timestamp conflict
    # may enter deduplication, relevance review, or later sentiment analysis.
    accepted_rows = [r for r in validated_rows if r["keep_for_analysis"] == "true"]
    rejected_rows = [r for r in validated_rows if r["keep_for_analysis"] != "true"]

    timestamp_fields = [
        "timestamp_gap_hours", "timestamp_validation_status", "timestamp_anomaly_reason",
        "validated_published_at_utc", "validated_time_source", "keep_for_analysis"
    ]
    dedup_fields = ["normalized_title", "title_duplicate_group_id", "title_duplicate_count", "is_canonical_title_record"]
    all_fields = original_fields + [f for f in timestamp_fields + dedup_fields if f not in original_fields]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    validated_path = OUT_DIR / "gkg_keyword_only_timestamp_validated.csv"
    dedup_path = OUT_DIR / "gkg_keyword_only_title_dedup.csv"
    review_path = OUT_DIR / "gkg_keyword_only_relevance_review.csv"
    rejected_path = OUT_DIR / "gkg_keyword_only_rejected_bad_time.csv"
    report_path = OUT_DIR / "gkg_keyword_only_quality_report.json"

    def write_csv(path: Path, fields: list[str], data: list[dict]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(data)

    write_csv(validated_path, all_fields, accepted_rows)
    write_csv(rejected_path, all_fields, rejected_rows)

    # Separate dedup view; source rows remain untouched in the validated/raw exports.
    canonical_rows = [r for r in accepted_rows if r["is_canonical_title_record"] == "true"]
    write_csv(dedup_path, all_fields, canonical_rows)

    review_fields = all_fields + ["relevance_status", "relevance_reason", "sentiment_label", "sentiment_score"]
    review_rows = []
    for row in accepted_rows:
        review = dict(row)
        review.update({
            "relevance_status": "待人工判斷",
            "relevance_reason": "",
            "sentiment_label": "",
            "sentiment_score": "",
        })
        review_rows.append(review)
    write_csv(review_path, review_fields, review_rows)

    status_counts = Counter(r["timestamp_validation_status"] for r in validated_rows)
    duplicate_groups = sum(1 for indices in groups.values() if len(indices) > 1)
    duplicate_extra_rows = sum(len(indices) - 1 for indices in groups.values() if len(indices) > 1)
    report = {
        "input_file": str(input_path),
        "input_rows": len(rows),
        "accepted_rows_with_valid_time": len(accepted_rows),
        "rejected_rows_missing_or_problematic_time": len(rejected_rows),
        "timestamp_validation_threshold_hours": MAX_TIMESTAMP_GAP_HOURS,
        "timestamp_status_counts": dict(status_counts),
        "normalized_title_groups": len(groups),
        "duplicate_title_groups": duplicate_groups,
        "duplicate_extra_rows_in_dedup_view": duplicate_extra_rows,
        "dedup_view_rows": len(canonical_rows),
        "relevance_review_rows": len(review_rows),
        "relevance_status_options": REVIEW_STATUSES,
        "sentiment_scoring_performed": False,
        "notes": [
            "只有時間有效且未發現時間衝突的列會進入時間驗證主檔、去重與相關性審查。",
            "缺少可用時間或 PAGE 與 GKG DATE 相差超過 24 小時者，排除於所有下游資料；另存拒收稽核 CSV。",
            "標題去重只做 Unicode NFKC、大小寫與空白正規化；不做語意合併。",
            "相似標題、跨站轉載仍需另行人工或語意審查，不在此步驟自動刪除。",
            "PAGE 時間與 GKG DATE 相差超過 24 小時時，整筆排除，不以 GKG DATE 覆蓋異常。",
            "GKG DATE 是 GDELT metadata，不代表已由新聞發布網站獨立驗證。",
            "本步驟不改動九個標題關鍵字、不執行情緒判斷，也不把無新聞標為中性。"
        ],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "outputs": {
            "timestamp_validated": str(validated_path),
            "title_dedup_view": str(dedup_path),
            "relevance_review_template": str(review_path),
            "rejected_bad_time_audit": str(rejected_path),
        },
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
