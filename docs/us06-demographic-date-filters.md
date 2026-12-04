# US06 — Demographic and date filters

**Issue:** #52 | **Sprint:** 2 | **Feature branch:** `feature/us06-demographic-date-filters` (built on `feature/us05-dashboard-overview`)

> As a dashboard user, I want to filter reports by demographic characteristics and date ranges, so that I can explore specific groups of reported cases.

## What was built

| Part | File | Responsibility |
| --- | --- | --- |
| Filter logic | `src/report_filters.py` | `filter_options()` lists the genders, age bounds and receipt dates present in the data. `apply_filters()` returns the three tables restricted to matching reports. |
| Sidebar | `app.py` | Gender multiselect, age slider, "include unknown age" checkbox and initial receipt date range. The overview KPIs, charts and association table are recomputed on the filtered tables. |

## Acceptance criteria

| Criterion | How it is met | Evidence |
| --- | --- | --- |
| Provide age, gender and date filters | Sidebar widgets built from `filter_options()`; a filter is only shown if its column exists | `test_options_describe_available_filter_values`, `test_sidebar_offers_gender_age_and_date_filters` |
| Update analytical results when filters change | The overview is rebuilt from the filtered tables on every change; "Showing X of Y reports" | `test_changing_a_filter_updates_the_overview`, `test_age_filter_updates_the_overview`, gender/age/date/combined logic tests |
| Preserve consistent report-level denominators | Filters choose reports; drug and reaction rows are kept only for those reports, and every percentage uses the matched reports | `test_gender_filter_keeps_only_selected_reports_and_their_records`, `test_overview_denominators_follow_the_filtered_reports` |
| Handle empty selections gracefully | Empty gender list or no matches returns empty tables with the original columns; the page shows a warning, zero KPIs and "No reports match" charts | `test_empty_selection_returns_empty_tables_without_errors`, `test_criteria_that_match_nothing_are_reported_as_empty`, `test_empty_selection_shows_a_warning_instead_of_failing` |

## Filtering rules

- **Gender (`GENDER_ENG`)**: values are trimmed; missing or blank values appear as "Unknown" so those reports can still be selected or excluded deliberately.
- **Age (`AGE_Y`)**: Health Canada's age converted to years, so ages recorded in months or days compare correctly. Bounds are inclusive. Reports without a usable age are kept by default and can be excluded with the checkbox. That choice changes the denominator, so it is left to the user and visible on screen.
- **Date (`DATINTRECEIVED`)**: the initial receipt date, consistent with US05 and US09. Bounds are inclusive. Undated reports are dropped once a date range is applied, because they cannot be placed inside it.
- **Combination**: criteria are combined with AND. An empty gender selection matches nothing on purpose. It is not treated as "all".
- **Whole reports**: a report is kept with all of its rows if any of its rows matches. Identifiers are normalized with the same rules as US04, so `0005` in the drug table matches report `5`.
- **Errors**: reversed age or date ranges, or a filter on a missing column, raise `ValueError` instead of silently returning misleading results.

Column names follow Health Canada's Canada Vigilance data structure. Please confirm `GENDER_ENG` and `AGE_Y` against the course data dictionary; if the provided files differ, only the constants at the top of `src/report_filters.py` need to change.

## Test-driven development

Python 3.13, pandas 3.0.5, plotly 7.2.0, streamlit 1.68.0, pytest 9.1.1. The full suite includes all US01, US04 and US05 tests.

| Phase | Commit message | Result (full suite) |
| --- | --- | --- |
| RED | `test: add failing US06 demographic and date filter tests (refs #52)` | 19 failed, 45 passed: `src.report_filters` did not exist and the sidebar had no filter widgets |
| GREEN | `feat: implement US06 demographic and date filters (refs #52)` | 64 passed |
| REFACTOR | `refactor: split filter criteria into masks and cache dashboard selections (refs #52)` | 64 passed, tests unchanged |

The refactor split the single filtering function into one mask helper per dimension with shared validation, made `is_empty` a derived property, and moved the column names into named constants. In `app.py` it caches the filter options and each filtered summary by the selected criteria (cheap to hash) instead of by the DataFrames, so returning to a previous selection is instant. On a synthetic table set the same size as the original data (151,004 reports, 856,399 drug rows, 631,915 reaction rows), a filter change takes about 3 seconds the first time.

```bash
python -m pytest tests/test_report_filters.py tests/test_dashboard_filters_app.py -q
python -m streamlit run app.py
```

## Integration notes for teammates

Any analysis can respect the same filters by taking `apply_filters(...)` output instead of the raw tables. For example, US09 can pass `filtered.reports` to `summarize_reporting_trends`, and US07/US08 can use `filtered.report_drugs` and `filtered.reactions`. Their denominators then match the overview.

## Definition of Done

Implementation and local tests are complete. Merge US05 first, then peer review and merge this branch, take screenshots of filtered views on the original data and close #52.
