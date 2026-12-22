import csv
import tempfile
import unittest
from pathlib import Path

from sentiment.prepare_sentiment_batches import prepare
from sentiment.import_sentiment_results import import_results
from sentiment.build_daily_features import build_features


class TestSentimentWorkflow(unittest.TestCase):
    def test_prepare_import_and_aggregate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            news = root / "news.csv"
            with news.open("w", encoding="utf-8-sig", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=[
                    "news_id", "market", "query_id", "published_at_taipei",
                    "published_at_utc", "title", "summary", "content", "url",
                ])
                writer.writeheader()
                writer.writerows([
                    {"news_id":"a", "market":"TW", "query_id":"TW_MARKET",
                     "published_at_taipei":"2025-01-02T09:00:00+08:00",
                     "title":"台股利多", "summary":"市場氣氛改善", "url":"https://example.com/a"},
                    {"news_id":"b", "market":"TW", "query_id":"TW_MARKET",
                     "published_at_taipei":"2025-01-02T10:00:00+08:00",
                     "title":"台股利空", "summary":"市場風險升高", "url":"https://example.com/b"},
                ])
            batch_dir = root / "batches"
            result = prepare(news, batch_dir, 10)
            self.assertEqual(len(result["batches"]), 1)
            batch = Path(result["batches"][0]["file"])
            result_csv = root / "result.csv"
            with result_csv.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=[
                    "news_id", "sentiment", "sentiment_score", "rationale"])
                writer.writeheader()
                writer.writerows([
                    {"news_id":"a", "sentiment":"Positive", "sentiment_score":"1", "rationale":"正面"},
                    {"news_id":"b", "sentiment":"Negative", "sentiment_score":"-1", "rationale":"負面"},
                ])
            labels = root / "labels.csv"
            self.assertEqual(import_results(batch, result_csv, labels), 2)
            features = root / "features.csv"
            self.assertEqual(build_features(news, labels, features), 1)
            with features.open("r", encoding="utf-8-sig", newline="") as stream:
                row = next(csv.DictReader(stream))
            self.assertEqual(row["n_news"], "2")
            self.assertEqual(row["sentiment_net"], "0.00000000")

    def test_import_rejects_partial_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = root / "batch.csv"
            result = root / "result.csv"
            for path, rows in [
                (batch, [{"news_id":"a","sentiment":"Positive","sentiment_score":"1","rationale":""},
                         {"news_id":"b","sentiment":"Neutral","sentiment_score":"0","rationale":""}]),
                (result, [{"news_id":"a","sentiment":"Positive","sentiment_score":"1","rationale":""}]),
            ]:
                with path.open("w", encoding="utf-8", newline="") as stream:
                    writer = csv.DictWriter(stream, fieldnames=[
                        "news_id", "sentiment", "sentiment_score", "rationale"])
                    writer.writeheader()
                    writer.writerows(rows)
            with self.assertRaisesRegex(ValueError, "Batch/result mismatch"):
                import_results(batch, result, root / "out.csv")


if __name__ == "__main__":
    unittest.main()
