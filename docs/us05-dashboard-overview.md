# US05 — Initial dashboard overview

**Issue:** #51 | **Sprint:** 2 | **Feature branch:** `feature/us05-dashboard-overview`

> As a dashboard user, I want an interactive overview of the Canada Vigilance datasets, so that I can understand the main characteristics of reported adverse reactions.

## What was built

| Part | File | Responsibility |
| --- | --- | --- |
| Overview indicators | `src/dashboard_overview.py` | `build_overview()` returns distinct report totals, record counts, records per report, the initial receipt date range, the report association breakdown and the US04 seriousness summary. |
| Charts | `src/visualizations.py` | Plotly figures for the seriousness classification and the six seriousness criteria. Figures only draw the tables they receive; they never recount. |
| Streamlit page | `app.py` | Sidebar navigation (Overview / About the data), KPI cards, charts, association table, data-quality panel and disclaimers. |

The page reuses existing, already-reviewed work instead of duplicating it: `load_datasets()` from US01 and `summarize_seriousness()` from US04. The report-ID normalization rules are imported from the US04 module; issue #49 tracks moving them into one shared helper for all modules.

## Acceptance criteria

| Criterion | How it is met | Evidence |
| --- | --- | --- |
| Display the total number of distinct reports | "Distinct reports" KPI from `build_overview().total_reports`; duplicates and zero-padded IDs count once | `test_counts_distinct_reports_and_record_totals`, `test_duplicate_and_zero_padded_report_ids_are_counted_once`, `test_overview_runs_and_shows_distinct_report_total` |
| Display summary indicators and seriousness visualizations | Drug/reaction record KPIs, % serious, classification and criteria charts, association table | `test_report_association_breakdown_uses_distinct_reports`, `test_average_records_per_report`, `test_visualizations.py` |
| Integrate existing data-loading and analytical functions | App loads through `load_datasets()`; overview calls `summarize_seriousness()` | `test_integrates_existing_seriousness_summary` |
| Provide clear navigation and analytical disclaimers | Sidebar radio navigation; disclaimer on the overview and About pages; note that criteria overlap | `test_sidebar_navigation_offers_overview_and_about_pages`, `test_overview_displays_analytical_disclaimer` |
| Run successfully using Streamlit | Streamlit `AppTest` runs `app.py` end to end on synthetic CSVs; missing data shows guidance rather than a traceback | `test_dashboard_app.py` |

## Design decisions

- **Distinct reports, not rows.** A report can have several drugs and reactions, so joining the tables and counting rows would inflate totals. Every count is based on distinct valid `REPORT_ID`s, and the association table (both / drugs only / reactions only / neither) always sums to the distinct report total.
- **Linked records versus raw rows** (changed after Sam's review on PR #58). A drug or reaction row only counts as a record when its `REPORT_ID` matches a known report. Rows with a missing ID, or an ID that is not in the reports table, are kept out of the KPI totals and out of the per-report averages, because dividing every raw row by the distinct report count would overstate drugs and reactions per report. They are not hidden: `DashboardOverview` keeps the raw totals too, and the Data quality panel shows how many unlinked rows were excluded.
- **`DATINTRECEIVED` for the date range**, following the US09 reasoning that it is the initial receipt date; `DATRECEIVED` is the latest receipt and can fall in 2026.
- **Same function for full and filtered data.** `build_overview()` accepts any subset of the three tables, so US06 filters can reuse it without new counting logic.
- **`CV_DATA_DIR` environment variable** lets tests (and teammates) point the app at another data folder. The default is still `data/`.
- **Charts show a message, not empty axes, when no reports match**, which US06 needs for empty filter selections.

## Test-driven development

Run with Python 3.13, pandas 3.0.5, plotly 7.2.0, streamlit 1.68.0 and pytest 9.1.1. The full suite includes the 23 existing US01/US04 tests.

| Phase | Commit message | Result (full suite) |
| --- | --- | --- |
| RED | `test: add failing US05 dashboard overview tests (refs #51)` | 20 failed, 25 passed. The overview module and chart functions did not exist, and the scaffold app had no KPIs, navigation or data-file guidance. (The disclaimer test already passed because the scaffold caption mentioned causation.) |
| GREEN | `feat: implement US05 dashboard overview page (refs #51)` | 45 passed |
| REFACTOR | `refactor: reuse report ID rules and split overview page rendering (refs #51)` | 45 passed, tests unchanged |

The refactor removed a duplicated copy of the report-ID rules in favour of the US04 implementation, made date parsing table-driven, replaced repeated validation with one helper, split `app.py` into small render functions and extracted a shared empty-chart helper. It also switched the association lookups to an object-dtype index: with pandas 3's Arrow-backed strings, `isin` over about 856,000 drug rows took around 1.8 s, and the overview now builds in about 2 s on a synthetic table set of the same size as the original data. This is the TDD refactor phase, not one of the two separate substantial refactoring activities.

```bash
python -m pytest tests/test_dashboard_overview.py tests/test_visualizations.py tests/test_dashboard_app.py -q
python -m streamlit run app.py
```

`test_visualizations.py` and `test_dashboard_app.py` skip automatically if plotly or streamlit are not installed (for example, in a CI job that installs only pandas and pytest). Install `requirements.txt` to run them.

## Definition of Done

Implementation and local tests are complete. Peer review, merge into `main`, a screenshot of the running dashboard on the original data and closing #51 remain.
