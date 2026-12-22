import unittest
from datetime import date
from historical_news_search import date_windows
from economic_calendar_run import month_ranges

class TestDateWindows(unittest.TestCase):
    def test_weekly_windows_cover_range(self):
        got = list(date_windows("2023-01-01", "2023-01-15", 7))
        self.assertEqual(got, [
            (date(2023,1,1), date(2023,1,8)),
            (date(2023,1,8), date(2023,1,15)),
            (date(2023,1,15), date(2023,1,16)),
        ])

    def test_month_ranges(self):
        self.assertEqual(list(month_ranges("2023-12-20", "2024-02-02")), [
            ("2023-12-20", "2023-12-31"),
            ("2024-01-01", "2024-01-31"),
            ("2024-02-01", "2024-02-02"),
        ])

if __name__ == "__main__":
    unittest.main()
