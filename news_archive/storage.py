from __future__ import annotations
import json
import hashlib
from pathlib import Path
import pandas as pd

RAW = Path("data/raw/gdelt_articles.jsonl")
OUT = Path("data/processed/news_archive.csv")
FAIL = Path("data/processed/failures.jsonl")

def article_id(url: str, title: str, published: str) -> str:
    key = (url.strip().lower() or f"{title.strip()}|{published}").encode("utf-8", "ignore")
    return hashlib.sha256(key).hexdigest()

def existing_ids() -> set[str]:
    if not RAW.exists():
        return set()
    found = set()
    with RAW.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                found.add(json.loads(line)["article_id"])
            except Exception:
                continue
    return found

def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

def rebuild_csv() -> int:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    if not RAW.exists():
        pd.DataFrame().to_csv(OUT, index=False, encoding="utf-8-sig")
        return 0
    rows = []
    with RAW.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    if not rows:
        return 0
    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["article_id"], keep="first")
    df = df.sort_values(["published_at_taipei", "region_group"], na_position="last")
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    return len(df)
