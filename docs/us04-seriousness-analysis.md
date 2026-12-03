# US04 — Adverse reaction report seriousness

**Issue:** #15 | **Sprint:** 1 | **Feature branch:** `feature/us04-seriousness-analysis`

## Purpose and integration

`src.seriousness.summarize_seriousness` is a reusable analytical function. It accepts the reports DataFrame, including a subset produced by the dashboard filters. It does not mutate the input or join the reaction and drug tables (which could multiply rows).

```python
from src.seriousness import summarize_seriousness

summary = summarize_seriousness(filtered_reports)
# KPI: summary.total_reports
# Classification chart: summary.classification
# Indicator chart: summary.indicators
# Data quality: summary.invalid_id_rows, summary.duplicate_id_rows
```

The classification table has `seriousness`, `count`, `percent`, and `denominator`.
The indicator table has `column`, `indicator`, positive/negative/unknown counts and percentages, and `denominator`. It includes all six seriousness criteria even when there are no reports.

### Rules and limitations

- The unit of analysis is one distinct positive integer `REPORT_ID`. Leading zeros and integral decimal representations are normalized without converting ID strings to floats. Missing, invalid and non-positive identifiers are excluded and counted; duplicate rows are reported separately.
- Codes 01 and 02 and English labels identify Serious and Not Serious. Unrecognized or missing evidence is unknown unless another valid code or label exists. If recognized values conflict within a report or between duplicate rows, the affected result is Unknown, not an arbitrary first-row choice.
- Indicator 1 is positive, 2 is negative; yes/no and true/false are accepted for cleaned input. Missing or conflicting values are Unknown. Unknown is **not** counted as negative.
- Percentages use all distinct valid report IDs, including Unknown. For empty data, counts and percentages are 0 with denominator 0. Decisions are independent for each indicator: a report may meet several criteria, so indicator percentages must not be added.
- Report counts indicate suspected adverse reaction reporting activity. They do not establish drug causality, event incidence, individual patient risk, or the number of unique patients.
- Analysis requires the original report identifier, seriousness code and label, and all six indicator columns. Missing required columns raise an informative error.

## Test-driven development evidence

The following sequence was executed locally on December 1, 2026 with Python 3.12 and pandas 2.2.3. The tests use the standard-library `unittest` runner and are compatible with the repository's pytest discovery. Pytest itself was not installed in the execution environment.

| Stage | Commit message | Observed result |
|---|---|---|
| RED | test: add failing US04 seriousness acceptance tests (refs #15) | 12 tests discovered; non-zero exit because `src.seriousness` did not exist. |
| GREEN | feat: implement US04 report-level seriousness summaries (refs #15) | 12 tests passed. |
| REFACTOR | refactor: centralize evidence resolution and group reports once (refs #15) | 12 tests passed again without changing the tests. |

Refactoring consolidates seven report-level aggregations into a single grouping and extracts shared ID normalization, evidence resolution and percentage helpers. This is the refactor phase of US04, not automatically a separate substantial-refactoring backlog item.

Run from the repository root:

```bash
python -m unittest discover -s tests -p test_seriousness_analysis.py -v
# Alternatively, after installing requirements:
python -m pytest tests/test_seriousness_analysis.py -q
```

Tests cover all categories and indicators, denominators, overlap, missing/invalid values, duplicate and conflicting reports, large IDs, all-invalid and empty inputs, missing columns, filtering and non-mutation.

## Full dataset validation

The provided `reports.csv` contains 151,004 rows, all with distinct valid IDs. The following results were independently reconciled against direct source-column frequency counts. The final function was executed using both `dtype=str` and pandas' inferred CSV dtypes; all assertions passed in both cases.

| Classification | Reports | Percent of all valid reports |
|---|---:|---:|
| Serious | 102,372 | 67.79% |
| Not Serious | 29,683 | 19.66% |
| Unknown | 18,949 | 12.55% |
| Total | 151,004 | 100.00% |

| Indicator | Positive | Negative | Unknown | Positive / all reports |
|---|---:|---:|---:|---:|
| Hospitalization required | 31,586 | 100,469 | 18,949 | 20.92% |
| Life-threatening | 2,324 | 129,731 | 18,949 | 1.54% |
| Death | 10,119 | 121,936 | 18,949 | 6.70% |
| Disability | 1,809 | 130,246 | 18,949 | 1.20% |
| Congenital anomaly | 411 | 131,644 | 18,949 | 0.27% |
| Other medically important condition | 80,705 | 51,350 | 18,949 | 53.45% |

To reproduce, place the original CSV in `data/reports.csv` (do not commit it) and run:

```python
import pandas as pd
from src.seriousness import summarize_seriousness

reports = pd.read_csv("data/reports.csv", dtype=str)
result = summarize_seriousness(reports)
assert result.total_reports == 151004
assert result.invalid_id_rows == result.duplicate_id_rows == 0
assert result.classification["count"].tolist() == [102372, 29683, 18949]
expected = {
    "HOSP_REQUIRED": 31586, "LIFE_THREATENING": 2324, "DEATH": 10119,
    "DISABILITY": 1809, "CONGENITAL_ANOMALY": 411,
    "OTHER_MEDICALLY_IMP_COND": 80705,
}
assert result.indicators.set_index("column")["positive_count"].to_dict() == expected
assert result.indicators["unknown_count"].eq(18949).all()
assert result.indicators[["positive_count", "negative_count", "unknown_count"]].sum(axis=1).eq(result.total_reports).all()
print(result.classification.to_string(index=False))
print(result.indicators.to_string(index=False))
```

## Definition of Done

Implementation and local test/data validation are complete. Team peer review, dashboard integration and verification after merge are pending; the story must not be marked Done until the agreed acceptance process is complete.
