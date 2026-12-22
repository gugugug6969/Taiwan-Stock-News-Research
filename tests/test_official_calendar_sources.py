import unittest
from official_calendar_sources import _parse_official_calendar_table


class OfficialCalendarParserTests(unittest.TestCase):
    def test_taiwan_explicit_date_row(self):
        html = """<table><tr><th>Data Category</th><th>Release</th></tr>
        <tr><td>Consumer prices CPI</td><td>2026/12/08</td></tr></table>"""
        rows = _parse_official_calendar_table(
            html, "TW", "DGBAS SDDS", "https://example.gov.tw/calendar"
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event_date"], "2026-12-08")
        self.assertEqual(rows[0]["country"], "TW")

    def test_ignores_reference_period_without_release_date(self):
        html = """<table><tr><td>GDP (2026Q3)</td><td>2026Q3</td></tr></table>"""
        rows = _parse_official_calendar_table(
            html, "TW", "DGBAS SDDS", "https://example.gov.tw/calendar"
        )
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
