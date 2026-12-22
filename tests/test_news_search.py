import unittest
from datetime import date
from unittest.mock import patch

from historical_news_search import search_window

class FakeResponse:
    content = b"""<?xml version="1.0" encoding="UTF-8"?>
    <rss version="2.0"><channel>
      <item>
        <title>Fed signals rates may remain elevated</title>
        <link>https://example.com/fed-story</link>
        <pubDate>Mon, 02 Jan 2023 10:00:00 GMT</pubDate>
        <source>Example News</source>
      </item>
    </channel></rss>"""
    def raise_for_status(self):
        pass

class TestNewsSearch(unittest.TestCase):
    @patch("historical_news_search.requests.get", return_value=FakeResponse())
    def test_rss_item_is_normalized(self, mocked_get):
        rows = search_window(
            query="Fed rates", market="US",
            start=date(2023, 1, 1), end_exclusive=date(2023, 1, 8)
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["market"], "US")
        self.assertEqual(rows[0]["title"], "Fed signals rates may remain elevated")
        self.assertEqual(rows[0]["coverage_status"], "unverified_search_index_not_complete")
        self.assertTrue(rows[0]["news_id"])
        self.assertEqual(mocked_get.call_count, 1)

if __name__ == "__main__":
    unittest.main()
