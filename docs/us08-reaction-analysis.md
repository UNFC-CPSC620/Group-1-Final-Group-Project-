# US08 — Adverse reactions and reaction categories

**Issue:** #16 | **Sprint:** 2 | **Branch:** `feature/us08-reaction-analysis`

## Analytical question and integration

Which MedDRA Preferred Terms (PTs) and System Organ Classes (SOCs) appear in the greatest number of distinct adverse reaction reports, overall or in a filtered report cohort?

`src.reaction_analysis.summarize_reactions` returns reusable table objects for a dashboard. It does not need a drug-to-reaction join or modify the input.

```python
from src.reaction_analysis import summarize_reactions

summary = summarize_reactions(reactions, report_ids=filtered_reports["REPORT_ID"], top_n=10)
# summary.preferred_terms: rank, preferred_term, report_count, percent, denominator
# summary.system_organ_classes: rank, system_organ_class, report_count, percent, denominator
# summary.total_reports and summary.reports_with_reactions: cohort diagnostics
# summary.unique_preferred_terms and summary.unique_system_organ_classes: all labels
# summary.missing_pt_rows and summary.missing_soc_rows: included reaction-row diagnostics
```

Pass the original or cleaned reaction table and filtered report IDs to preserve the report cohort denominator, including reports with no reaction records. With no explicit cohort, the denominator is all distinct valid report IDs present in the supplied reaction frame. Top-N truncates the displayed ranking only, not the denominator or number of unique terms/categories. Omitting top-N returns every ranked label.

## Rules and limitations

- Counting unit: distinct positive integer REPORT_ID per PT or SOC. Duplicate report-label rows do not inflate counts, and different PTs in the same SOC count a report only once for that SOC.
- Leading zeros and integral decimal IDs are normalized without floating-point conversion. Invalid IDs are excluded and counted. With an explicit cohort, valid reaction rows outside the cohort are excluded and counted separately.
- Each label is stripped of surrounding whitespace; missing/blank labels are excluded independently of the other dimension. Missing-label reports remain in the denominator. Standardized MedDRA names retain their original spelling and case; no medical recoding is attempted.
- Rank by descending report count, then ascending label as a deterministic tie-breaker. Rank is the sequential display position; top-N must be a positive integer or None.
- Empty and all-missing results retain their table schemas. A missing required column raises an informative error.
- Percentages represent the share of reports in the selected cohort mentioning a term/category, not the probability of experiencing a reaction. One report may contain many terms/categories, so percentages need not sum to 100%. The source contains suspected reports, not evidence of causation or incidence. Terms such as "Drug ineffective" and "Off label use" are reported PTs, not an assessment of treatment effectiveness or safety.

## TDD evidence (December 1, 2026)

Executed with Python 3.12 and pandas 2.2.3. The tests use unittest and can be discovered by pytest; pytest was not installed in this execution environment.

| Phase | Commit message | Observed result |
| --- | --- | --- |
| RED | test: add failing US08 reaction ranking acceptance tests (refs #16) | 14 tests discovered; non-zero exit because the reaction analysis module did not exist. |
| GREEN | feat: implement US08 report-level PT and SOC rankings (refs #16) | All 14 acceptance tests passed. |
| REFACTOR | refactor: share reaction label cleaning and ranking logic (refs #16) | Same 14 tests passed without modification. |

Refactoring extracts shared label-cleaning and ranking functions for both dimensions and eliminates repeated aggregation logic. It is the US08 TDD refactor phase, not automatically a separate substantial-refactoring backlog activity.

```bash
python -m unittest discover -s tests -p test_reaction_analysis.py -v
# With project requirements installed:
python -m pytest tests/test_reaction_analysis.py -q
```

Tests cover distinct-report counts, repeated PTs and SOCs, overlapping percentages, deterministic ties, valid and invalid top-N, missing labels and columns, invalid and large report IDs, empty data, explicit and pre-filtered cohorts, and non-mutation.

## Original-data validation

The 631,915 reaction rows relate to all 151,004 reports. There are 631,915 distinct REACTION_ID values; no invalid report IDs or orphan reaction rows were observed. Seventeen reaction rows lack each classification. The final function was executed on string and inferred CSV dtypes. Every PT and SOC count was independently reconciled with direct report-label deduplication and grouping.

| Metric | Verified value |
| --- | ---: |
| Distinct reports | 151,004 |
| Distinct non-missing PTs | 9,194 |
| Distinct non-missing SOCs | 27 |
| Missing PT rows | 17 |
| Missing SOC rows | 17 |

**Top five preferred terms** (share of all 151,004 reports):

| Preferred term | Distinct reports | Share |
| --- | ---: | ---: |
| Drug ineffective | 23,583 | 15.62% |
| Off label use | 20,798 | 13.77% |
| Fatigue | 9,262 | 6.13% |
| Pneumonia | 9,131 | 6.05% |
| Death | 8,197 | 5.43% |

**Top five system organ classes** (same denominator):

| SOC | Distinct reports | Share |
| --- | ---: | ---: |
| General disorders and administration site conditions | 78,407 | 51.92% |
| Injury, poisoning and procedural complications | 44,809 | 29.67% |
| Infections and infestations | 36,467 | 24.15% |
| Gastrointestinal disorders | 33,398 | 22.12% |
| Nervous system disorders | 25,142 | 16.65% |

As a filter-integration check, restricting the cohort to the 102,372 reports labeled Serious includes 484,459 reaction rows. The leading PT becomes Off label use (16,156 distinct reports; 15.78% of this cohort). This is a descriptive comparison of reporting patterns, not a causal inference.

### Reproduce

Place the original datasets in `data/` without committing them. From the repository root:

```python
import pandas as pd
from src.reaction_analysis import summarize_reactions

reports = pd.read_csv("data/reports.csv", dtype=str)
reactions = pd.read_csv("data/reactions.csv", dtype=str)
result = summarize_reactions(reactions, report_ids=reports["REPORT_ID"])
assert result.total_reports == result.reports_with_reactions == 151004
assert result.input_rows == result.included_reaction_rows == 631915
assert result.invalid_id_rows == result.excluded_cohort_rows == 0
assert result.missing_pt_rows == result.missing_soc_rows == 17
assert result.unique_preferred_terms == 9194
assert result.unique_system_organ_classes == 27
for column, table, label in [
    ("PT_NAME_ENG", result.preferred_terms, "preferred_term"),
    ("SOC_NAME_ENG", result.system_organ_classes, "system_organ_class"),
]:
    expected = (reactions.dropna(subset=[column])
                .drop_duplicates(["REPORT_ID", column]).groupby(column).size())
    assert table.set_index(label)["report_count"].to_dict() == expected.to_dict()
    assert table["denominator"].eq(result.total_reports).all()
print(result.preferred_terms.head(5))
print(result.system_organ_classes.head(5))
```

## Definition of Done

Implementation and local testing/data validation are complete. Independent review, integration with the cleaned dataset and dashboard, and post-merge testing remain pending. Do not move this story to Done until acceptance and peer review are satisfied.
