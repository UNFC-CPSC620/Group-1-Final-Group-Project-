"""Demographic and date filters for the dashboard (US06).

Filters decide which *reports* are kept. Drug and reaction records are then
kept only for those reports, so every downstream summary shares the same
report-level denominator and no join can inflate the counts.
"""

from dataclasses import dataclass

import pandas as pd

from src.dashboard_overview import parse_receipt_dates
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


@dataclass
class ReportFilter:
    """Selected criteria; None means "do not filter on this dimension"."""

    genders: list[str] | None = None
    age_range: tuple[float, float] | None = None
    include_unknown_age: bool = True
    date_range: tuple | None = None


@dataclass
class FilteredData:
    reports: pd.DataFrame
    report_drugs: pd.DataFrame
    reactions: pd.DataFrame
    matched_reports: int
    total_reports: int

    @property
    def is_empty(self) -> bool:
        return self.matched_reports == 0


def gender_labels(values: pd.Series) -> pd.Series:
    """Trimmed gender labels with missing or blank values shown as Unknown."""
    text = values.astype("string").str.strip()
    return text.mask(text.eq("").fillna(True), UNKNOWN)


def _ages(reports: pd.DataFrame) -> pd.Series:
    return pd.to_numeric(reports[AGE_COLUMN], errors="coerce")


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
    min_age, max_age = _bounds(_ages(reports)) if AGE_COLUMN in columns else (None, None)
    first, last = (_bounds(parse_receipt_dates(reports[DATE_COLUMN]))
                   if DATE_COLUMN in columns else (None, None))
    return FilterOptions(_gender_options(reports), min_age, max_age, first, last)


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
        keep &= parse_receipt_dates(reports[DATE_COLUMN]).between(start, end)
    return keep


def _rows_for(frame: pd.DataFrame, report_ids: pd.Index) -> pd.DataFrame:
    # Object dtype keeps isin on a hash table; Arrow-backed strings are much slower here.
    ids = _canonical_ids(frame["REPORT_ID"]).astype(object)
    return frame[ids.isin(report_ids).to_numpy()]


def apply_filters(reports: pd.DataFrame, report_drugs: pd.DataFrame,
                  reactions: pd.DataFrame, criteria: ReportFilter) -> FilteredData:
    """Return the three tables restricted to reports matching every criterion.

    Gender values are compared after trimming; missing gender is "Unknown".
    Age bounds are inclusive and unknown ages are kept only when requested.
    Date bounds are inclusive; undated reports are dropped when a date range
    is applied. An empty gender list deliberately matches nothing. A report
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
    )
