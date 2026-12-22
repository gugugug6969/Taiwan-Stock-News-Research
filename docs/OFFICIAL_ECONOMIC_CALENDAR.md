# Official economic calendar sources (no paid API)

The production pipeline uses public official publisher pages and does not require Trading Economics, FRED, or any other paid API subscription/key.

## United States
- BLS annual release schedules: https://www.bls.gov/schedule/2023/home.htm through https://www.bls.gov/schedule/2026/home.htm. Includes labor-market and inflation releases such as Employment Situation, CPI, PPI, JOLTS, and related BLS releases.
- BEA annual release schedules: https://www.bea.gov/news/schedule/full-2023 through https://www.bea.gov/news/schedule/full-2026. Includes GDP, Personal Income and Outlays (including PCE-related releases), trade and other BEA releases.
- Federal Reserve FOMC calendar: https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm. Includes scheduled policy meetings and minutes release dates.

## Taiwan
- DGBAS Advance Release Calendar by year: https://eng.stat.gov.tw/News_NoticeCalendar_EN.aspx?n=4011&year=2023 through year=2026. The calendar gives official scheduled dates/times for major statistical releases. Some rows may express a latest-by date (NLT).
- Central Bank of Taiwan monetary-policy release archive: https://www.cbc.gov.tw/en/lp-1025-2.html and its paginated archive pages. Includes actual publication dates for monetary-policy decisions and minutes.

## Run

```bash
python -m pip install -r requirements.txt
python official_economic_calendar_run.py --start 2023-01-01 --end 2026-12-23
```

run_all.py invokes this collector automatically after the news and CNYES collectors. It does not inspect or require TE_API_KEY.

## Research and point-in-time cautions
- The calendar contains official scheduled/actual publication dates and event names. It does not supply market consensus/forecast values. Those fields are intentionally null, not fabricated.
- A schedule page is not itself a point-in-time archive of every schedule revision. A current annual schedule may reflect later changes. Preserve each raw HTML response and retrieval timestamp; do not claim that the first announced schedule is reconstructed unless archived vintages are separately obtained.
- US BLS/BEA annual pages and Taiwan DGBAS annual calendar are parsed per year. CBC archive pages are collected as actual release records.
- Any source that returns no parseable events is flagged as empty_or_unparsed; inspect the retained HTML and error log before using it.
- All 2026 observations remain out-of-sample and must not be used for training, tuning, feature selection, or sentiment-rule calibration.
