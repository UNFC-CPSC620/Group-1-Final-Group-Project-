# US11 — Compare reported patient outcomes

**Issue:** #54 | **Sprint:** 2 | **Feature branch:** `feature/us11-patient-outcomes` (built on `feature/us06-demographic-date-filters`)

> As a dashboard user, I want to compare reported patient outcomes, so that I can better understand the distribution of outcomes across reported cases.

## What was built

| Part | File | Responsibility |
| --- | --- | --- |
| Outcome summary | `src/patient_outcomes.py` | `summarize_outcomes()` assigns one outcome per distinct report and returns counts, percentages and the share among known outcomes. |
| Chart | `src/visualizations.py` | `outcome_chart()`: horizontal bars of reports per outcome, with an empty-state message. |
| Dashboard | `app.py` | "Patient outcomes" section with chart, table and an explanation of Unknown vs Not reported. It uses the filtered reports, so it follows the US06 filters. |

## Acceptance criteria

| Criterion | How it is met | Evidence |
| --- | --- | --- |
| Summarize outcomes using distinct reports | One outcome per distinct valid `REPORT_ID`; duplicate rows and zero-padded IDs count once | `test_counts_each_outcome_once_per_distinct_report`, `test_duplicate_rows_for_a_report_are_counted_once`, `test_invalid_report_ids_are_excluded_and_counted` |
| Display counts and percentages | Table and chart show `reports` and `percent` (of all reports), plus `percent_of_known` for comparing known outcomes | `test_percentages_use_all_distinct_reports`, `test_share_of_known_outcomes_excludes_unknown_and_missing`, `test_overview_shows_patient_outcome_counts_and_percentages` |
| Handle missing or unknown outcomes separately | Two separate categories, always listed last: **Unknown** (reported as unknown, or conflicting) and **Not reported** (blank or missing) | `test_counts_each_outcome_once_per_distinct_report`, `test_conflicting_outcomes_for_one_report_are_unknown`, `test_known_outcomes_are_ordered_by_frequency_then_unknown_and_missing_last` |

The dashboard test `test_patient_outcomes_follow_the_active_filters` also confirms the section respects the US06 filters.

## Design decisions

- **Two denominators, clearly named.** `percent` divides by every distinct report, so the column sums to 100% and nothing is hidden. `percent_of_known` divides only by reports with a known outcome, which is the fairer basis for comparing outcomes against each other. It is left empty for Unknown and Not reported.
- **Unknown and Not reported are different facts.** "Unknown" means someone reported the outcome as unknown. "Not reported" means no outcome was recorded. Combining them would hide data-quality information.
- **Conflicts become Unknown**, following the US04 rule for conflicting evidence across duplicate rows. A missing value on one duplicate row does not override a known outcome on another.
- **Labels are matched case-insensitively and trimmed.** The first spelling found is shown.
- **The section is optional.** If an extract has no `OUTCOME_ENG` column, the rest of the dashboard still works.

## Test-driven development

Python 3.13, pandas 3.0.5, plotly 7.2.0, streamlit 1.68.0, pytest 9.1.1.

| Phase | Commit message | Result (full suite) |
| --- | --- | --- |
| RED | `test: add failing US11 patient outcome tests (refs #54)` | 14 failed, 64 passed: `src.patient_outcomes` and the dashboard section did not exist |
| GREEN | `feat: implement US11 patient outcome summary (refs #54)` | 78 passed |
| REFACTOR | `refactor: vectorize report-level outcome classification (refs #54)` | 78 passed, tests unchanged |

The GREEN version classified reports in a Python loop, one group at a time. It was correct but took **99 seconds** on a synthetic table the size of the original data (151,004 reports). The refactor replaced the loop with a single vectorized `groupby` aggregation and split the function into small helpers, with named constants for the categories. The same data now takes **0.22 seconds**, with identical results. The refactor also added hover text to the chart and moved the dashboard section into its own `render_outcomes()` function.

```bash
python -m pytest tests/test_patient_outcomes.py tests/test_outcomes_app.py -q
```

Please confirm `OUTCOME_ENG` against the course data dictionary. If the column is named differently, only `OUTCOME_COLUMN` in `src/patient_outcomes.py` needs to change.

## Definition of Done

Implementation and local tests are complete. Peer review, merge after US06, a screenshot of the outcomes section on the original data and closing #54 remain.
