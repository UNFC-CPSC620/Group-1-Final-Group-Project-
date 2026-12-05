# US12 — Export analytical results

**Issue:** #55 | **Sprint:** 2 | **Feature branch:** `feature/us12-export-results` (built on `feature/us11-patient-outcomes`)

> As a dashboard user, I want to export summarized analytical results, so that I can use them for further reporting and analysis.

## What was built

| Part | File | Responsibility |
| --- | --- | --- |
| Export tables | `src/result_exports.py` | `export_tables()` turns the dashboard summaries into readable tables. `to_csv_bytes()` writes one table; `combined_csv_bytes()` writes all tables in one long-format file. |
| Dashboard | `app.py` | "Export results" section: one "Download all results (CSV)" button plus one button per table, built from the same filtered summaries shown on screen. |

## Acceptance criteria

| Criterion | How it is met | Evidence |
| --- | --- | --- |
| Export aggregated results as CSV | Five summary tables (summary, seriousness classification, seriousness criteria, report association, patient outcomes) and a combined file | `test_exports_one_aggregated_table_per_result`, `test_csv_bytes_round_trip_with_headers_and_no_index`, `test_combined_export_labels_each_row_with_its_table`, `test_overview_offers_csv_downloads` |
| Respect active dashboard filters | Exports are built from the filtered summaries, and the current filter settings are written into the summary table, so every file documents how it was produced | `test_exports_respect_the_active_filters`, `test_downloads_stay_available_after_filtering` |
| Include meaningful column names | Internal names are mapped to readable headers such as "Distinct reports", "Percent of reports" and "Percent of known outcomes" | `test_tables_use_meaningful_column_names` |
| Avoid exporting unnecessary individual records | Only aggregate tables are exported. No report, drug or reaction identifiers and no row-level data. | `test_no_individual_records_or_identifiers_are_exported` |

## Design decisions

- **Exports reuse the on-screen summaries.** Nothing is recalculated for export, so a downloaded file always matches what the user sees, including the filters.
- **Each file documents itself.** The summary table records the filter settings (for example "Filter: Gender = Female"), so an exported file can be interpreted later without the dashboard.
- **The summary uses the same linked counts as the KPIs.** Drug and reaction records in the export are rows linked to a known report, and the unlinked rows are listed on their own lines, matching the US05 fix from the PR #58 review.
- **Two formats.** Separate CSVs are easiest to chart in Excel. The combined long-format file (`Table, Category, Measure, Value`) is easiest to load into another tool in one step.
- **Percentages are rounded to two decimals**, and files are UTF-8 with a byte-order mark so Excel displays accented characters correctly.
- **The outcome table is optional.** It is exported only when the data includes outcomes, matching US11.

## Test-driven development

Python 3.13, pandas 3.0.5, plotly 7.2.0, streamlit 1.68.0, pytest 9.1.1.

| Phase | Commit message | Result (full suite) |
| --- | --- | --- |
| RED | `test: add failing US12 result export tests (refs #55)` | 10 failed, 78 passed: `src.result_exports` and the download buttons did not exist |
| GREEN | `feat: implement US12 CSV export of aggregated results (refs #55)` | 88 passed |
| REFACTOR | `refactor: declare export column specs and share table titles (refs #55)` | 88 passed, tests unchanged |

The refactor replaced four hand-written table conversions with one declarative column specification, so adding a table means adding one entry. It replaced the row-by-row loop in the combined export with a vectorized `melt`. It also moved the table titles into one shared constant used by both the export module and the dashboard buttons, and switched to Excel-friendly UTF-8.

Streamlit's test harness can check that the download buttons exist but cannot easily read the downloaded bytes. The file contents are therefore verified through the export functions on filtered data, and the dashboard tests confirm the buttons are present before and after filtering.

```bash
python -m pytest tests/test_result_exports.py tests/test_exports_app.py -q
```

## Definition of Done

Implementation and local tests are complete. Peer review, merge after US11, an example exported file and screenshot for the report, and closing #55 remain.
