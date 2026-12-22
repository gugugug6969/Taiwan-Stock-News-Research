"""Free official economic-calendar source adapters.

Sources:
- US BLS archived annual release schedules (2023-2026).
- US Federal Reserve FOMC meeting/minutes calendar.
- Taiwan DGBAS advance release calendar and CBC advance release calendar.

The collector records the publisher's stated date/time and source URL. It does
not invent consensus/forecast values or silently treat reference periods as
release dates. Raw HTML is retained by the runner for auditability.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "AcademicResearchCalendar/1.0 (contact: research use)"}
TIMEOUT = 45

BLS_YEAR_URL = "https://www.bls.gov/schedule/{year}/home.htm"
BEA_YEAR_URL = "https://www.bea.gov/news/schedule/full-{year}"
FED_FOMC_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
TW_DGBAS_URL = "https://eng.stat.gov.tw/News_NoticeCalendar_EN.aspx?n=4011&year={year}"
TW_CBC_URL = "https://www.cbc.gov.tw/en/lp-1025-2.html"
TW_CBC_PAGE_URL = "https://www.cbc.gov.tw/en/lp-1025-2-{page}-20.html"


def get_page(url: str) -> tuple[str, bytes]:
    last_error = None
    for attempt in range(5):
        try:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            response.raise_for_status()
            response.encoding = response.apparent_encoding or response.encoding
            return response.text, response.content
        except requests.RequestException as exc:
            last_error = exc
            if attempt < 4:
                import time
                time.sleep(min(30, 2 ** attempt))
    raise last_error


def _base_row(country: str, event_date: str, title: str, category: str,
              source: str, url: str, release_time: str = "",
              timezone_name: str = "") -> dict:
    return {
        "country": country,
        "event_date": event_date,
        "event_time_local": release_time or None,
        "source_timezone": timezone_name or None,
        "event_name": title.strip(),
        "category": category,
        "source": source,
        "source_url": url,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "actual_value": None,
        "previous_value": None,
        "forecast_value": None,
        "data_status": "release_schedule_only",
    }


def fetch_us_bls_year(year: int) -> tuple[list[dict], bytes]:
    url = BLS_YEAR_URL.format(year=year)
    html, raw = get_page(url)
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    # BLS annual archive uses month sections and rows containing date, time,
    # and release title. Parse table rows first to preserve column boundaries.
    for tr in soup.find_all("tr"):
        cells = [" ".join(x.stripped_strings) for x in tr.find_all(["th", "td"])]
        if not cells:
            continue
        joined = " ".join(cells)
        date_match = re.search(
            r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)\s+"
            r"(?P<day>\d{1,2}),?\s+(?P<year>20\d{2})", joined, re.I
        )
        if not date_match:
            date_match = re.search(
                r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December)\s+"
                r"(?P<day>\d{1,2}),?\s+(?P<year>20\d{2})", " ".join(tr.stripped_strings), re.I
            )
        if not date_match or int(date_match.group("year")) != year:
            continue
        event_date = datetime.strptime(
            f"{date_match.group('month')} {date_match.group('day')} {year}", "%B %d %Y"
        ).date().isoformat()
        time_match = re.search(r"\b(\d{1,2}:\d{2}\s*[AP]M)\b", joined, re.I)
        title = " ".join(cells[2:]) if len(cells) >= 3 else joined
        title = re.sub(r"\s+", " ", title).strip()
        if time_match:
            title = title.replace(time_match.group(0), "").strip()
        if not title or title.lower() in {"release", "date time release"}:
            continue
        category = "labor" if re.search(r"employment|job openings|unemployment|wages", title, re.I) else (
            "inflation" if re.search(r"consumer price|producer price|price index|earnings", title, re.I) else "other"
        )
        rows.append(_base_row("US", event_date, title, category, "BLS", url,
                              time_match.group(1) if time_match else "", "America/New_York"))
    # De-duplicate repeated table representations.
    unique = {(r["event_date"], r["event_name"]): r for r in rows}
    return sorted(unique.values(), key=lambda x: (x["event_date"], x["event_name"])), raw



def fetch_us_bea_year(year: int) -> tuple[list[dict], bytes]:
    url = BEA_YEAR_URL.format(year=year)
    html, raw = get_page(url)
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    month_names = "January|February|March|April|May|June|July|August|September|October|November|December"
    for tr in soup.find_all("tr"):
        cells = [" ".join(c.stripped_strings) for c in tr.find_all(["th", "td"])]
        if len(cells) < 2:
            continue
        joined = " ".join(cells)
        match = re.search(rf"\b({month_names})\s+(\d{{1,2}})\s+(\d{{1,2}}:\d{{2}}\s*[AP]M)\b", joined, re.I)
        if not match:
            continue
        try:
            event_date = datetime.strptime(
                f"{year} {match.group(1)} {match.group(2)}", "%Y %B %d"
            ).date().isoformat()
        except ValueError:
            continue
        title = " ".join(cells[2:]) if len(cells) >= 3 else joined
        title = re.sub(r"\s+", " ", title).strip()
        title = re.sub(r"\bView\s*$", "", title).strip()
        category = "growth" if re.search(r"GDP|gross domestic product", title, re.I) else (
            "consumption_inflation" if re.search(r"personal income|personal consumption|PCE", title, re.I) else "other"
        )
        rows.append(_base_row("US", event_date, title, category, "BEA", url,
                              match.group(3), "America/New_York"))
    unique = {(r["event_date"], r["event_name"]): r for r in rows}
    return sorted(unique.values(), key=lambda r: (r["event_date"], r["event_name"])), raw

def fetch_us_fomc() -> tuple[list[dict], bytes]:
    html, raw = get_page(FED_FOMC_URL)
    soup = BeautifulSoup(html, "html.parser")
    text = re.sub(r"\s+", " ", soup.get_text(" ", strip=True))
    rows = []
    month_names = ("January|February|March|April|May|June|July|August|September|October|November|December")
    # Each section is headed "YYYY FOMC Meetings"; isolate it before parsing.
    headings = soup.find_all(["h2", "h3", "h4"])
    for heading in headings:
        match_year = re.search(r"(20\d{2})\s+FOMC Meetings", heading.get_text(" ", strip=True), re.I)
        if not match_year:
            continue
        year = int(match_year.group(1))
        section_text = []
        node = heading
        for _ in range(100):
            node = node.find_next()
            if node is None:
                break
            if node.name in {"h2", "h3", "h4"} and re.search(r"20\d{2}\s+FOMC Meetings", node.get_text(" ", strip=True), re.I):
                break
            if node.name in {"p", "div", "li", "td", "h5"}:
                section_text.append(node.get_text(" ", strip=True))
        block = re.sub(r"\s+", " ", " ".join(section_text))
        cross_month_spans = []
        for cross in re.finditer(rf"\b({month_names})/({month_names})\s+(\d{{1,2}})\s*[-–]\s*(\d{{1,2}})", block):
            cross_month_spans.append(cross.span())
            month, last = cross.group(2), int(cross.group(4))
            try:
                day = datetime.strptime(f"{year} {month} {last}", "%Y %B %d").date().isoformat()
            except ValueError:
                continue
            rows.append(_base_row("US", day, "FOMC monetary policy meeting / policy decision",
                                  "monetary_policy", "Federal Reserve", FED_FOMC_URL,
                                  "14:00", "America/New_York"))
        for m in re.finditer(rf"\b({month_names})\s+(\d{{1,2}})(?:\s*[-–]\s*(\d{{1,2}}))?", block):
            if any(m.start() >= left and m.end() <= right for left, right in cross_month_spans):
                continue
            month, last = m.group(1), int(m.group(3) or m.group(2))
            try:
                day = datetime.strptime(f"{year} {month} {last}", "%Y %B %d").date().isoformat()
            except ValueError:
                continue
            rows.append(_base_row("US", day, "FOMC monetary policy meeting / policy decision",
                                  "monetary_policy", "Federal Reserve", FED_FOMC_URL,
                                  "14:00", "America/New_York"))
        for m in re.finditer(rf"\(Released\s+({month_names})\s+(\d{{1,2}}),\s*(20\d{{2}})\)", block, re.I):
            month, day, release_year = m.group(1), int(m.group(2)), int(m.group(3))
            try:
                event_date = datetime.strptime(f"{release_year} {month} {day}", "%Y %B %d").date().isoformat()
            except ValueError:
                continue
            rows.append(_base_row("US", event_date, f"FOMC meeting minutes ({year} meeting)",
                                  "monetary_policy_minutes", "Federal Reserve", FED_FOMC_URL,
                                  "", "America/New_York"))
    unique = {(r["event_date"], r["event_name"], r["category"]): r for r in rows}
    return sorted(unique.values(), key=lambda x: (x["event_date"], x["event_name"])), raw


def _parse_official_calendar_table(html: str, country: str, source: str, url: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    month_numbers = {
        "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
        "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
    }
    for table in soup.find_all("table"):
        table_rows = table.find_all("tr")
        if not table_rows:
            continue
        top_rows = table_rows[:5]
        top_text = " ".join(" ".join(c.stripped_strings) for tr in top_rows for c in tr.find_all(["th", "td"]))
        if "release" not in top_text.lower() and "發布" not in top_text:
            continue
        month_headers = []
        for tr in top_rows:
            for cell in tr.find_all(["th", "td"]):
                token = re.search(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b", " ".join(cell.stripped_strings), re.I)
                if token:
                    month_headers.append(month_numbers[token.group(1).lower()])
        if not month_headers:
            continue

        for tr in table_rows[1:]:
            cells = [" ".join(cell.stripped_strings) for cell in tr.find_all(["th", "td"])]
            offset = len(cells) - len(month_headers)
            if offset < 1:
                continue
            release_months = [None] * offset + month_headers
            if len(cells) < 2:
                continue
            title = cells[0].strip()
            if not title or title in {"^", "Foot notes"}:
                continue
            for idx, cell in enumerate(cells[1:], start=1):
                if idx >= len(release_months) or not release_months[idx]:
                    continue
                # SDDS tables state the release day and the reference period,
                # e.g. "23 (Nov/26)"; the table column supplies the release month.
                match = re.search(
                    r"\b(NLT\s*)?(\d{1,2})\s*\(([A-Za-z]{3})/(\d{2})\)",
                    cell, re.I
                )
                if not match:
                    continue
                day = int(match.group(2))
                reference_month = month_numbers.get(match.group(3).lower())
                reference_year = 2000 + int(match.group(4))
                release_month = release_months[idx]
                release_year = reference_year + (1 if release_month <= (reference_month or 0) else 0)
                try:
                    event_date = datetime(release_year, release_month, day).date().isoformat()
                except ValueError:
                    continue
                suffix = " (no later than)" if match.group(1) else ""
                rows.append(_base_row(
                    country, event_date, title + suffix, "official_statistics",
                    source, url, "", "Asia/Taipei"
                ))

            # Also accept explicit ISO or ROC-style dates from newer HTML variants.
            for y, m, d in re.findall(r"\b(20\d{2})[年/-](\d{1,2})[月/-](\d{1,2})日?\b", " ".join(cells)):
                try:
                    event_date = datetime(int(y), int(m), int(d)).date().isoformat()
                except ValueError:
                    continue
                rows.append(_base_row(country, event_date, title, "official_statistics",
                                      source, url, "", "Asia/Taipei"))
    unique = {(r["event_date"], r["event_name"], r["source"]): r for r in rows}
    return sorted(unique.values(), key=lambda r: (r["event_date"], r["event_name"]))

def fetch_taiwan_dgbas_year(year: int) -> tuple[list[dict], bytes]:
    url = TW_DGBAS_URL.format(year=year)
    html, raw = get_page(url)
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    month_numbers = {
        "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
        "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    }
    for table in soup.find_all("table"):
        trs = table.find_all("tr")
        header_cells = []
        header_months = []
        header_years = []
        for tr in trs[:5]:
            cells = [" ".join(c.stripped_strings) for c in tr.find_all(["th", "td"])]
            parsed = []
            for cell in cells:
                match = re.search(
                    r"\b(January|February|March|April|May|June|July|August|September|October|November|December)\s+(20\d{2})\b",
                    cell, re.I
                )
                if not match:
                    match = re.search(
                        r"\b(20\d{2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\b",
                        cell, re.I
                    )
                    if match:
                        parsed.append((month_numbers[match.group(2).lower()], int(match.group(1))))
                else:
                    parsed.append((month_numbers[match.group(1).lower()], int(match.group(2))))
            if len(parsed) >= 2:
                header_cells, header_months = cells, [x[0] for x in parsed]
                header_years = [x[1] for x in parsed]
                break
        if not header_months:
            continue
        for tr in trs[1:]:
            cells = [" ".join(c.stripped_strings) for c in tr.find_all(["th", "td"])]
            if len(cells) < len(header_months) + 2:
                continue
            # DGBAS table starts with serial number, agency, and data item;
            # month columns follow. Use the final N cells to tolerate merged cells.
            offset = len(cells) - len(header_months)
            title = cells[2] if len(cells) > 2 else cells[0]
            if not title or title in {"^", "Release Form"}:
                continue
            for i, (release_month, release_year) in enumerate(zip(header_months, header_years)):
                cell = cells[offset + i]
                match = re.search(r"\b(NLT\s*)?(\d{1,2})\s*(?:\d{1,2}:\d{2})?\s*\(", cell, re.I)
                if not match:
                    continue
                day = int(match.group(2))
                try:
                    event_date = datetime(release_year, release_month, day).date().isoformat()
                except ValueError:
                    continue
                rows.append(_base_row(
                    "TW", event_date, title + (" (no later than)" if match.group(1) else ""),
                    "official_statistics", "DGBAS Advance Release Calendar", url,
                    "", "Asia/Taipei"
                ))
    unique = {(r["event_date"], r["event_name"]): r for r in rows}
    return sorted(unique.values(), key=lambda r: (r["event_date"], r["event_name"])), raw


def fetch_taiwan_cbc_page(page: int) -> tuple[list[dict], bytes, str]:
    url = TW_CBC_URL if page == 1 else TW_CBC_PAGE_URL.format(page=page)
    html, raw = get_page(url)
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for tr in soup.find_all("tr"):
        cells = [" ".join(c.stripped_strings) for c in tr.find_all(["th", "td"])]
        text = " ".join(cells) if cells else " ".join(tr.stripped_strings)
        match = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text)
        if not match or not re.search(r"monetary policy|discount rate|policy meeting", text, re.I):
            continue
        try:
            event_date = datetime(int(match.group(1)), int(match.group(2)), int(match.group(3))).date().isoformat()
        except ValueError:
            continue
        title = re.sub(r"\s+", " ", text).strip()
        rows.append(_base_row("TW", event_date, title, "monetary_policy",
                              "Central Bank of Taiwan", url, "", "Asia/Taipei"))
    # Some CBC list layouts are div/list based rather than tables.
    if not rows:
        for item in soup.find_all(["li", "p", "div"]):
            text = re.sub(r"\s+", " ", item.get_text(" ", strip=True))
            match = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text)
            if not match or not re.search(r"monetary policy|discount rate|policy meeting", text, re.I):
                continue
            try:
                event_date = datetime(int(match.group(1)), int(match.group(2)), int(match.group(3))).date().isoformat()
            except ValueError:
                continue
            rows.append(_base_row("TW", event_date, text, "monetary_policy",
                                  "Central Bank of Taiwan", url, "", "Asia/Taipei"))
    unique = {(r["event_date"], r["event_name"]): r for r in rows}
    return sorted(unique.values(), key=lambda r: (r["event_date"], r["event_name"])), raw, url

def collect_official_calendars(start_year: int, end_year: int):
    """Return independent official-source results so one failure won't hide others."""
    results = []
    for year in range(start_year, end_year + 1):
        try:
            rows, raw = fetch_us_bls_year(year)
            results.append(("US", f"bls_{year}", rows, raw, BLS_YEAR_URL.format(year=year), None))
        except Exception as exc:
            results.append(("US", f"bls_{year}", [], b"", BLS_YEAR_URL.format(year=year), repr(exc)))
        try:
            rows, raw = fetch_us_bea_year(year)
            results.append(("US", f"bea_{year}", rows, raw, BEA_YEAR_URL.format(year=year), None))
        except Exception as exc:
            results.append(("US", f"bea_{year}", [], b"", BEA_YEAR_URL.format(year=year), repr(exc)))
        try:
            rows, raw = fetch_taiwan_dgbas_year(year)
            results.append(("TW", f"dgbas_{year}", rows, raw, TW_DGBAS_URL.format(year=year), None))
        except Exception as exc:
            results.append(("TW", f"dgbas_{year}", [], b"", TW_DGBAS_URL.format(year=year), repr(exc)))

    try:
        rows, raw = fetch_us_fomc()
        results.append(("US", "fomc", rows, raw, FED_FOMC_URL, None))
    except Exception as exc:
        results.append(("US", "fomc", [], b"", FED_FOMC_URL, repr(exc)))

    # CBC monetary-policy release archive is paginated; collect the available
    # archive pages and retain page-level raw HTML for audit.
    for page in range(1, 9):
        try:
            rows, raw, url = fetch_taiwan_cbc_page(page)
            results.append(("TW", f"cbc_monetary_policy_page_{page}", rows, raw, url, None))
        except Exception as exc:
            url = TW_CBC_URL if page == 1 else TW_CBC_PAGE_URL.format(page=page)
            results.append(("TW", f"cbc_monetary_policy_page_{page}", [], b"", url, repr(exc)))
    return results
