#!/usr/bin/env python
"""Pilot inference for a public Chinese financial FinBERT model.

This is an evaluation-only script. It never writes into the production sentiment
dataset and does not convert model predictions into the thesis' five-level scale.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_ID = "yiyanghkust/finbert-tone-chinese"
LABELS = {0: "neutral", 1: "positive", 2: "negative"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--input",
        default="data/processed/gkg_keyword_only_title_dedup.csv",
        help="CSV containing deduplicated news titles",
    )
    parser.add_argument(
        "--output",
        default="data/processed/model_pilot/finbert_tone_chinese_pilot.csv",
        help="Separate pilot output; production data is never overwritten",
    )
    parser.add_argument("--title-column", default="title")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--max-length", type=int, default=128)
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        raise FileNotFoundError(f"Input CSV not found: {input_path}")

    df = pd.read_csv(input_path)
    if args.title_column not in df.columns:
        raise ValueError(
            f"Title column '{args.title_column}' not found. "
            f"Available columns: {list(df.columns)}"
        )

    texts = df[args.title_column].fillna("").astype(str).tolist()
    if not any(text.strip() for text in texts):
        raise ValueError("No non-empty titles found.")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_ID)
    model = AutoModelForSequenceClassification.from_pretrained(MODEL_ID)
    model.to(device)
    model.eval()

    all_probs = []
    for start in range(0, len(texts), args.batch_size):
        batch = texts[start : start + args.batch_size]
        encoded = tokenizer(
            batch,
            padding=True,
            truncation=True,
            max_length=args.max_length,
            return_tensors="pt",
        )
        encoded = {key: value.to(device) for key, value in encoded.items()}
        with torch.no_grad():
            logits = model(**encoded).logits
            probs = torch.softmax(logits, dim=-1).cpu().tolist()
        all_probs.extend(probs)

    # The model card explicitly documents index order: neutral, positive, negative.
    for index, label in LABELS.items():
        df[f"finbert_p_{label}"] = [row[index] for row in all_probs]

    predicted_indices = [max(range(len(row)), key=row.__getitem__) for row in all_probs]
    df["finbert_predicted_label"] = [LABELS[index] for index in predicted_indices]
    df["finbert_model_id"] = MODEL_ID
    df["finbert_model_note"] = (
        "Pilot only; trained on approximately 8k private analyst-report sentences. "
        "Not yet validated for Taiwan Traditional Chinese news headlines."
    )

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

    print(f"Model: {MODEL_ID}")
    print(f"Device: {device}")
    print(f"Rows processed: {len(df)}")
    print(f"Output: {output_path}")
    print("This is a pilot prediction file, not the official thesis sentiment dataset.")


if __name__ == "__main__":
    main()
