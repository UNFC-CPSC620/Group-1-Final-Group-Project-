# US09 — Monthly adverse reaction reporting trends

**Issue:** #17 | **Sprint:** 2 | **Branch:** `feature/us09-reporting-trends`

## Analytical question and integration

How do the number of initially received adverse reaction reports vary month by month in the selected cohort and reporting period?

The data dictionary defines `DATINTRECEIVED` as the date the report was initially received, whereas `DATRECEIVED` is the latest receipt date. The provided cohort was initially received in 2024–2025; using the latest receipt date would incorrectly introduce 2026 into this analysis. Neither field is the reaction onset date.

```python
from src.reporting_trends import summarize_reporting_trends

summary = summarize_reporting_trends(
    demographic_filtered_reports, start_date="2024-01-01", end_date="2025-12-31"
)
# summary.monthly: month_start, year, month, report_count, mom_percent
# summary.annual: year, report_count
# summary.selected_reports, summary.total_reports and data-quality diagnostics
```

The dashboard can plot the monthly count against `month_start` and present annual totals. Apply demographic filtering before calling the function; pass the intended date bounds explicitly instead of pre-dropping missing dates or conflicting duplicated reports when possible. A pre-filtered input is supported, but diagnostics refer only to supplied rows.

## Counting and data-quality rules

- Count each distinct positive integer REPORT_ID once. Normalize leading zeros and integral decimal representations without floating-point conversion. Exclude and count invalid IDs; duplicate ID rows are counted for transparency.
- Parse the source's English day-month-year strings (two- or four-digit years), ISO date strings, naive ISO date-times and cleaned datetime values. Dates are normalized to a day. Two-digit years follow pandas' stated format behavior; the original source is 2024–2025. Missing/blank and invalid nonblank values are counted separately. Ambiguous numeric/slash dates and timezone-bearing strings are not guessed.
- For duplicate IDs with one agreeing valid receipt day, count once even if other rows are missing/invalid. If valid dates disagree, exclude the report from the trend and increment the conflicting-date diagnostic. No arbitrary date selection or double-counting.
- Date filters are inclusive of both days and applied after resolving duplicate dates. Infer an omitted bound from the resolved dates; when no dates allow inference (or an inferred range is reversed), return an empty series. With both explicit valid bounds, every month in the selected interval exists even when the input is empty. Zero-count months are retained; annual totals sum the selected months.
- Counts reconcile: total valid distinct reports = selected + excluded by date bounds + undated + conflicting-date reports. Row-level missing/invalid-date diagnostics refer to rows with valid IDs.
- Month-over-month percentage is `(current - previous) / previous * 100`; undefined in the first displayed month or after a zero-count month (NaN, not infinity or zero). A partial first/last month or year is not comparable to a complete period; label partial periods appropriately in the dashboard.
- Counts reflect suspected adverse reaction reporting activity, not incidence, event onset, causation, or individual risk. Changes may reflect reporting practices and the dataset's coverage.

## Test-driven development

Executed December 1, 2026 with Python 3.12 and pandas 2.2.3. Tests use unittest, are pytest-compatible, and were run using unittest because pytest was not installed.

| Phase | Commit message | Actual test result |
| --- | --- | --- |
| RED | test: add failing US09 monthly reporting trend tests (refs #17) | 15 specifications discovered; non-zero exit because the reporting trends module did not exist. |
| GREEN | feat: implement US09 initial-receipt monthly and annual trends (refs #17) | All 15 tests passed. |
| REFACTOR | refactor: centralize date parsing and report-date aggregation (refs #17) | Same 15 tests passed unchanged. |

The refactor uses one grouped min/max resolution for conflicting duplicate receipt dates, centralizes date format matching, and extracts the monthly-table constructor. This is the TDD refactor phase, not automatically a standalone substantial refactoring backlog activity.

```bash
python -m unittest discover -s tests -p test_reporting_trends.py -v
# Alternatively after installing project dependencies:
python -m pytest tests/test_reporting_trends.py -q
```

Test coverage includes initial vs latest receipt date, chronology and year boundaries, zero months, exact day filters, empty periods, duplicate/conflicting dates, invalid IDs and dates, accepted formats, month-over-month changes, missing columns and non-mutation.

## Verified results on the original data

All 151,004 rows have distinct valid report IDs, valid initial receipt dates and no duplicates or conflicts. The original dates span January 1, 2024 through December 31, 2025. Every monthly count independently reconciled against direct initial-receipt grouping, both with raw strings and with integer IDs/cleaned pandas datetimes.

| Month | 2024 | 2025 |
| --- | ---: | ---: |
| January | 6,516 | 6,131 |
| February | 6,468 | 5,949 |
| March | 6,449 | 6,605 |
| April | 7,073 | 6,839 |
| May | 7,438 | 6,224 |
| June | 5,917 | 6,175 |
| July | 6,260 | 6,254 |
| August | 6,207 | 5,599 |
| September | 5,826 | 6,033 |
| October | 6,466 | 6,426 |
| November | 5,631 | 6,140 |
| December | 6,100 | 6,278 |
| **Annual total** | **76,351** | **74,653** |

2025 recorded 1,698 fewer initially received reports than 2024 (2.22% lower). May 2024 was the highest-volume month (7,438), and August 2025 the lowest (5,599). This is a descriptive trend, not a change in adverse reaction incidence or clinical risk.

For January 15–March 10, 2025, inclusive, the verified monthly counts are 3,982, 5,949 and 1,931, respectively (11,862 selected reports); the boundary months are partial.

### Reproduce

Use the original `data/reports.csv` without committing it.

```python
import pandas as pd
from src.reporting_trends import summarize_reporting_trends

reports = pd.read_csv("data/reports.csv", dtype=str)
initial = pd.to_datetime(reports["DATINTRECEIVED"], format="%d-%b-%y")
expected = (reports.assign(initial=initial).drop_duplicates("REPORT_ID")
            .groupby(pd.Grouper(key="initial", freq="MS")).size())
result = summarize_reporting_trends(reports)
assert result.total_reports == result.selected_reports == 151004
assert len(result.monthly) == 24
assert result.monthly.set_index("month_start")["report_count"].to_dict() == expected.to_dict()
assert result.annual["report_count"].tolist() == [76351, 74653]
assert result.invalid_id_rows == result.duplicate_id_rows == 0
assert result.undated_reports == result.conflicting_date_reports == 0
filtered = summarize_reporting_trends(reports, start_date="2025-01-15", end_date="2025-03-10")
assert filtered.monthly["report_count"].tolist() == [3982, 5949, 1931]
assert filtered.selected_reports == 11862
print(result.monthly.to_string(index=False))
print(result.annual.to_string(index=False))
```

## Definition of Done

Implementation and local validation are complete. Independent review, cleaned-data/dashboard integration and post-merge testing remain pending; keep the story open until accepted.
