import unittest
from unittest.mock import patch

from official_calendar_sources import (
    fetch_taiwan_dgbas_year,
    fetch_us_bea_year,
    fetch_us_bls_year,
)


class OfficialCalendarParserTests(unittest.TestCase):
    @patch("official_calendar_sources.get_page")
    def test_taiwan_dgbas_year_month_columns(self, get_page):
        html = """<table>
        <tr><th>No</th><th>Agency</th><th>Item</th>
        <th>2026 October</th><th>2026 November</th></tr>
        <tr><td>1</td><td>DGBAS</td><td>Labor force statistics</td>
        <td>23 16:00 (Sep 2026)</td><td>23 16:00 (Oct 2026)</td></tr>
        </table>"""
        get_page.return_value = (html, html.encode())
        rows, raw = fetch_taiwan_dgbas_year(2026)
        self.assertEqual([r["event_date"] for r in rows], ["2026-10-23", "2026-11-23"])
        self.assertEqual(rows[0]["country"], "TW")
        self.assertTrue(raw)

    @patch("official_calendar_sources.get_page")
    def test_bls_release_row(self, get_page):
        html = """<table><tr><td>Friday, January 9, 2026</td>
        <td>08:30 AM</td><td>Employment Situation for December 2025</td></tr></table>"""
        get_page.return_value = (html, html.encode())
        rows, _ = fetch_us_bls_year(2026)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event_date"], "2026-01-09")
        self.assertEqual(rows[0]["source"], "BLS")

    @patch("official_calendar_sources.get_page")
    def test_bea_release_row(self, get_page):
        html = """<table><tr><td>January 30 8:30 AM</td><td>News</td>
        <td>Gross Domestic Product, Fourth Quarter (Advance Estimate)</td></tr></table>"""
        get_page.return_value = (html, html.encode())
        rows, _ = fetch_us_bea_year(2025)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["event_date"], "2025-01-30")
        self.assertEqual(rows[0]["category"], "growth")


if __name__ == "__main__":
    unittest.main()
