import unittest
from datetime import date

from cnyes_news_run import effective_start, normalize_articles, stable_news_id


class TestCnyesAdapter(unittest.TestCase):
    def test_effective_start_clamps_to_lookback(self):
        self.assertEqual(
            effective_start("2023-01-01", "2026-12-22", 730),
            date(2024, 12, 23),
        )

    def test_effective_start_keeps_recent_requested_start(self):
        self.assertEqual(
            effective_start("2025-01-01", "2026-12-22", 730),
            date(2025, 1, 1),
        )

    def test_effective_start_rejects_inverted_range(self):
        with self.assertRaises(ValueError):
            effective_start("2026-01-02", "2026-01-01", 730)

    def test_normalize_article_preserves_content_and_timestamps(self):
        rows = normalize_articles([{
            "Date": "2026-01-05",
            "Time": "09:30:00",
            "Author": "Reporter",
            "Head": "台股新聞標題",
            "HashTag": "台股,市場",
            "url": "https://news.cnyes.com/news/id/123456",
            "Content": "新聞正文",
        }], raw_timestamps={"123456": 1767576600})
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["market"], "TW")
        self.assertEqual(row["source"], "CNYES")
        self.assertEqual(row["title"], "台股新聞標題")
        self.assertEqual(row["content"], "新聞正文")
        self.assertEqual(row["published_raw"], "1767576600")
        self.assertEqual(row["published_at_taipei"], "2026-01-05T09:30:00+08:00")
        self.assertEqual(row["published_at_utc"], "2026-01-05T01:30:00+00:00")
        self.assertEqual(row["news_id"], stable_news_id(row["url"]))

    def test_normalize_ignores_missing_url(self):
        rows = normalize_articles([{
            "Date": "2026-01-05", "Time": "09:30:00", "url": "",
        }])
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
