#!/usr/bin/env python
"""Evaluation-only pilot for hw2942 Chinese financial-news sentiment v2.

Uses the model's verified config mapping: 0=Negative, 1=Neutral, 2=Positive.
Writes only to model_pilot; never changes production sentiment data.
"""
from __future__ import annotations
import argparse
from pathlib import Path
import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_ID = "hw2942/bert-base-chinese-finetuning-financial-news-sentiment-v2"
EXPECTED_ID2LABEL = {0: "Negative", 1: "Neutral", 2: "Positive"}
LABELS = {0: "negative", 1: "neutral", 2: "positive"}

def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--input", default="data/processed/gkg_keyword_only_title_dedup.csv")
    p.add_argument("--output", default="data/processed/model_pilot/finbert_chinese_financial_news_v2_pilot.csv")
    p.add_argument("--title-column", default="title")
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--max-length", type=int, default=128)
    p.add_argument("--compare", default=None, help="Optional first-model pilot CSV for title-aligned comparison")
    args = p.parse_args()

    source = Path(args.input)
    if not source.exists():
        raise FileNotFoundError(f"Input CSV not found: {source}")
    df = pd.read_csv(source)
    if args.title_column not in df.columns:
        raise ValueError(f"Missing title column {args.title_column!r}; columns={list(df.columns)}")
    texts = df[args.title_column].fillna("").astype(str).tolist()
    if not any(t.strip() for t in texts):
        raise ValueError("No non-empty titles.")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID)
    raw_mapping = model.config.id2label
    mapping = {int(k): str(v).lower() for k, v in raw_mapping.items()}
    expected = {k: v.lower() for k, v in EXPECTED_ID2LABEL.items()}
    if mapping != expected:
        raise RuntimeError(f"Unexpected model label mapping: {raw_mapping}; expected {EXPECTED_ID2LABEL}")
    model.to(device)
    model.eval()

    all_probs = []
    for start in range(0, len(texts), args.batch_size):
        batch = texts[start:start + args.batch_size]
        enc = tokenizer(batch, padding=True, truncation=True, max_length=args.max_length, return_tensors="pt")
        enc = {k: v.to(device) for k, v in enc.items()}
        with torch.no_grad():
            all_probs.extend(torch.softmax(model(**enc).logits, dim=-1).cpu().tolist())

    for idx, label in LABELS.items():
        df[f"finbert_v2_p_{label}"] = [row[idx] for row in all_probs]
    df["finbert_v2_predicted_label"] = [
        LABELS[max(range(len(row)), key=row.__getitem__)] for row in all_probs
    ]
    df["finbert_v2_model_id"] = MODEL_ID
    df["finbert_v2_model_note"] = (
        "Pilot only; model card reports 2000 training and 329 validation examples. "
        "License is not specified on the model card; not approved as production or commercial use."
    )

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False, encoding="utf-8-sig")

    if args.compare:
        first_path = Path(args.compare)
        if not first_path.exists():
            raise FileNotFoundError(f"Comparison CSV not found: {first_path}")
        first = pd.read_csv(first_path)
        required = {args.title_column, "finbert_predicted_label"}
        if not required.issubset(first.columns):
            raise ValueError(f"First-model CSV must contain {sorted(required)}")
        keys = [args.title_column]
        if "url" in df.columns and "url" in first.columns:
            keys = ["url"]
        left = df[keys + ["finbert_v2_predicted_label"]].copy()
        right = first[keys + ["finbert_predicted_label"]].copy()
        comparison = left.merge(right, on=keys, how="left", validate="one_to_one")
        comparison["prediction_agreement"] = (
            comparison["finbert_v2_predicted_label"] == comparison["finbert_predicted_label"]
        )
        cmp_out = out.with_name("finbert_models_comparison.csv")
        comparison.to_csv(cmp_out, index=False, encoding="utf-8-sig")
        print(f"Comparison: {cmp_out}; matched={comparison['finbert_predicted_label'].notna().sum()}")

    print(f"Model: {MODEL_ID}")
    print(f"Verified label mapping: {raw_mapping}")
    print(f"Device: {device}; rows: {len(df)}")
    print(f"Output: {out}")
    print("Pilot only: do not treat predictions as verified thesis sentiment labels.")

if __name__ == "__main__":
    main()
