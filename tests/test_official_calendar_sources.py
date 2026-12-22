import unittest
from official_calendar_sources import _parse_official_calendar_table


class OfficialCalendarParserTests(unittest.TestCase):
    def test_taiwan_sdds_release_month_columns(self):
        html = """<table>
        <tr><th>Data Category</th><th>Notes</th><th>Release Dec</th><th>Release Jan</th><th>Release Feb</th></tr>
        <tr><td>Consumer prices</td><td></td><td>8 (Nov/26)</td><td>8 (Dec/26)</td><td>5 (Jan/27)</td></tr>
        </table>"""
        rows = _parse_official_calendar_table(
            html, "TW", "DGBAS SDDS", "https://example.gov.tw/calendar"
        )
        dates = [r["event_date"] for r in rows]
        self.assertEqual(dates, ["2026-12-08", "2027-01-08", "2027-02-05"])

    def test_ignores_reference_period_without_release_date(self):
        html = """<table><tr><th>Data Category</th><th>Release Dec</th></tr>
        <tr><td>GDP (2026Q3)</td><td></td></tr></table>"""
        rows = _parse_official_calendar_table(
            html, "TW", "DGBAS SDDS", "https://example.gov.tw/calendar"
        )
        self.assertEqual(rows, [])


if __name__ == "__main__":
    unittest.main()
