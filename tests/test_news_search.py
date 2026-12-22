import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from historical_news_search import (
    _parse_published, _stable_id, date_windows, save_raw_response, search_window,
)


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
    def test_rss_item_and_raw_response(self, mocked_get):
        rows, raw_xml = search_window(
            query="Fed rates", market="US",
            start=date(2023, 1, 1), end_exclusive=date(2023, 1, 8),
            query_id="US_MONETARY_POLICY",
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["market"], "US")
        self.assertEqual(rows[0]["query_id"], "US_MONETARY_POLICY")
        self.assertEqual(rows[0]["title"], "Fed signals rates may remain elevated")
        self.assertEqual(rows[0]["coverage_status"], "unverified_search_index_not_complete")
        self.assertEqual(rows[0]["content_status"], "not_attempted")
        self.assertTrue(rows[0]["published_at_utc"].endswith("+00:00"))
        self.assertEqual(raw_xml, FakeResponse.content)
        self.assertEqual(mocked_get.call_count, 1)

    def test_naive_timestamp_is_not_assumed_utc(self):
        raw, tz_name, utc_value, taipei_value = _parse_published("2023-01-02 10:00:00")
        self.assertEqual(raw, "2023-01-02 10:00:00")
        self.assertEqual(tz_name, "unknown")
        self.assertEqual(utc_value, "")
        self.assertEqual(taipei_value, "")

    def test_clean_html_collapses_whitespace_and_decodes_entities(self):
        from historical_news_search import _clean_html
        self.assertEqual(_clean_html("<b>Fed</b>   raises &amp; holds"), "Fed raises & holds")

    def test_stable_id(self):
        self.assertEqual(
            _stable_id("TW", "title", "https://example.com"),
            _stable_id("TW", "title", "https://example.com"),
        )

    def test_save_raw_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("historical_news_search.SOURCE_RESPONSE_DIR", tmp):
                path = save_raw_response(
                    b"<rss/>", "US", "US_TEST", date(2023, 1, 1), date(2023, 1, 8)
                )
                self.assertTrue(Path(path).exists())
                self.assertEqual(Path(path).read_bytes(), b"<rss/>")


if __name__ == "__main__":
    unittest.main()
