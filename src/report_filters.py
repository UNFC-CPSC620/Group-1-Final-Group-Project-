"""Demographic and date filters for the dashboard (US06).

Filters decide which *reports* are kept. Drug and reaction records are then
kept only for those reports, so every downstream summary shares the same
report-level denominator and no join can inflate the counts.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.dashboard_overview import build_overview, parse_receipt_dates
from src.seriousness import _canonical_ids  # shared ID rules; see issue #49

UNKNOWN = "Unknown"
GENDER_COLUMN = "GENDER_ENG"
AGE_COLUMN = "AGE_Y"          # age converted to years by Health Canada
DATE_COLUMN = "DATINTRECEIVED"  # initial receipt date, as in US09


@dataclass
class FilterOptions:
    """Values the sidebar can offer; None means the column is unavailable."""

    genders: list[str] | None
    min_age: float | None
    max_age: float | None
    first_date: pd.Timestamp | None
    last_date: pd.Timestamp | None
    unknown_age_reports: int = 0   # missing, negative or non-finite age
    undated_reports: int = 0       # no parseable initial receipt date


@dataclass
class ReportFilter:
    """Selected criteria; None means "do not filter on this dimension"."""

    genders: list[str] | None = None
    age_range: tuple[float, float] | None = None
    include_unknown_age: bool = True
    date_range: tuple | None = None
    include_undated: bool = True


@dataclass
class FilteredData:
    reports: pd.DataFrame
    report_drugs: pd.DataFrame
    reactions: pd.DataFrame
    matched_reports: int
    total_reports: int

    report_ids: pd.Index | None = None
    period: tuple[pd.Timestamp, pd.Timestamp] | None = None

    @property
    def is_empty(self) -> bool:
        return self.matched_reports == 0


def gender_labels(values: pd.Series) -> pd.Series:
    """Trimmed gender labels with missing or blank values shown as Unknown."""
    text = values.astype("string").str.strip()
    return text.mask(text.eq("").fillna(True), UNKNOWN)


def _ages(reports: pd.DataFrame) -> pd.Series:
    """Ages in years; missing, text, negative and infinite values become unknown."""
    ages = pd.to_numeric(reports[AGE_COLUMN], errors="coerce").astype(float)
    return ages.where(np.isfinite(ages) & ages.ge(0))


def _report_count(reports: pd.DataFrame, rows: pd.Series) -> int:
    """Distinct valid report IDs among the flagged rows."""
    return int(_canonical_ids(reports["REPORT_ID"])[rows.to_numpy()].nunique())


def _gender_options(reports: pd.DataFrame) -> list[str] | None:
    if GENDER_COLUMN not in reports.columns:
        return None
    found = set(gender_labels(reports[GENDER_COLUMN]))
    return sorted(found - {UNKNOWN}) + ([UNKNOWN] if UNKNOWN in found else [])


def _bounds(values: pd.Series):
    values = values.dropna()
    return (values.min(), values.max()) if len(values) else (None, None)


def filter_options(reports: pd.DataFrame) -> FilterOptions:
    """Describe the genders, age bounds and receipt dates present in the data."""
    columns = reports.columns
    min_age = max_age = first = last = None
    unknown_age = undated = 0
    if AGE_COLUMN in columns:
        ages = _ages(reports)
        min_age, max_age = _bounds(ages)
        unknown_age = _report_count(reports, ages.isna())
    if DATE_COLUMN in columns:
        dates = parse_receipt_dates(reports[DATE_COLUMN])
        first, last = _bounds(dates)
        undated = _report_count(reports, dates.isna())
    return FilterOptions(_gender_options(reports), min_age, max_age, first, last,
                         unknown_age, undated)


def _require(reports: pd.DataFrame, column: str, dimension: str) -> None:
    if column not in reports.columns:
        raise ValueError(f"Cannot filter by {dimension}: {column} column is missing")


def _ordered(low, high, name: str):
    if low > high:
        raise ValueError(f"Invalid {name} range: start is after end")
    return low, high


def _report_mask(reports: pd.DataFrame, criteria: ReportFilter) -> pd.Series:
    """Combine the selected criteria with AND logic, row by row."""
    keep = pd.Series(True, index=reports.index)
    if criteria.genders is not None:
        _require(reports, GENDER_COLUMN, "gender")
        keep &= gender_labels(reports[GENDER_COLUMN]).isin(list(criteria.genders))
    if criteria.age_range is not None:
        _require(reports, AGE_COLUMN, "age")
        low, high = _ordered(*criteria.age_range, "age")
        ages = _ages(reports)
        keep &= ages.between(low, high) | (criteria.include_unknown_age & ages.isna())
    if criteria.date_range is not None:
        _require(reports, DATE_COLUMN, "date")
        start, end = _ordered(*map(pd.Timestamp, criteria.date_range), "date")
        dates = parse_receipt_dates(reports[DATE_COLUMN])
        keep &= dates.between(start, end) | (criteria.include_undated & dates.isna())
    return keep


def _rows_for(frame: pd.DataFrame, report_ids: pd.Index) -> pd.DataFrame:
    # Object dtype keeps isin on a hash table; Arrow-backed strings are much slower here.
    ids = _canonical_ids(frame["REPORT_ID"]).astype(object)
    return frame[ids.isin(report_ids).to_numpy()]


def apply_filters(reports: pd.DataFrame, report_drugs: pd.DataFrame,
                  reactions: pd.DataFrame, criteria: ReportFilter) -> FilteredData:
    """Return the three tables restricted to reports matching every criterion.

    Gender values are compared after trimming; missing gender is "Unknown".
    Age bounds are inclusive; missing, negative or non-finite ages are unknown
    and kept only when requested. Date bounds are inclusive; undated reports
    are kept unless include_undated is False. An empty gender list deliberately matches nothing. A report
    is kept with all of its rows if any of its rows matches. Inputs are not
    modified. Raise ValueError for reversed ranges or a missing filter column.
    """
    ids = _canonical_ids(reports["REPORT_ID"])
    kept = pd.Index(ids[_report_mask(reports, criteria)].dropna().unique(), dtype=object)
    return FilteredData(
        reports=_rows_for(reports, kept),
        report_drugs=_rows_for(report_drugs, kept),
        reactions=_rows_for(reactions, kept),
        matched_reports=len(kept),
        total_reports=int(ids.nunique()),
        report_ids=kept,
        period=(None if criteria.date_range is None
                else tuple(pd.Timestamp(value) for value in criteria.date_range)),
    )


def _reports_where(reports: pd.DataFrame, column: str, unknown) -> int:
    return _report_count(reports, unknown(reports)) if column in reports.columns else 0


QUALITY_MEASURES = [
    "Rows with invalid report IDs",
    "Duplicate report ID rows",
    "Drug rows not linked to a known report",
    "Reaction rows not linked to a known report",
    "Reports with unknown age",
    "Reports without a receipt date",
]


def quality_counts(reports: pd.DataFrame, report_drugs: pd.DataFrame,
                   reactions: pd.DataFrame) -> list[int]:
    """Counts for QUALITY_MEASURES, in the same order."""
    overview = build_overview(reports, report_drugs, reactions)
    return [
        overview.seriousness.invalid_id_rows,
        overview.seriousness.duplicate_id_rows,
        overview.unlinked_drug_records,
        overview.unlinked_reaction_records,
        _reports_where(reports, AGE_COLUMN, lambda frame: _ages(frame).isna()),
        _reports_where(reports, DATE_COLUMN,
                       lambda frame: parse_receipt_dates(frame[DATE_COLUMN]).isna()),
    ]


def quality_table(reports: pd.DataFrame, report_drugs: pd.DataFrame,
                  reactions: pd.DataFrame, selected: FilteredData,
                  source_counts: list[int] | None = None) -> pd.DataFrame:
    """Data-quality counts for the source files beside the selected reports.

    Filtering keeps only rows with a valid, known report ID, so invalid and
    unlinked rows are a property of the source data and are 0 for any selection.
    Pass precomputed source_counts to avoid recounting the full files.
    """
    if source_counts is None:
        source_counts = quality_counts(reports, report_drugs, reactions)
    return pd.DataFrame({
        "Measure": QUALITY_MEASURES,
        "Source data": source_counts,
        "Selected reports": quality_counts(selected.reports, selected.report_drugs,
                                           selected.reactions),
    })
