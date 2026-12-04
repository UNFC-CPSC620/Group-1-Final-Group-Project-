"""Demographic and date filters for the dashboard (US06)."""

from dataclasses import dataclass

import pandas as pd

from src.dashboard_overview import parse_receipt_dates
from src.seriousness import _canonical_ids


@dataclass
class FilterOptions:
    genders: list
    min_age: float | None
    max_age: float | None
    first_date: pd.Timestamp | None
    last_date: pd.Timestamp | None


@dataclass
class ReportFilter:
    genders: list | None = None
    age_range: tuple | None = None
    include_unknown_age: bool = True
    date_range: tuple | None = None


@dataclass
class FilteredData:
    reports: pd.DataFrame
    report_drugs: pd.DataFrame
    reactions: pd.DataFrame
    matched_reports: int
    total_reports: int
    is_empty: bool


def gender_labels(values):
    text = values.astype("string").str.strip()
    return text.mask(text.eq("") | text.isna(), "Unknown").fillna("Unknown")


def filter_options(reports):
    genders = None
    if "GENDER_ENG" in reports.columns:
        found = set(gender_labels(reports["GENDER_ENG"]))
        genders = sorted(found - {"Unknown"})
        if "Unknown" in found:
            genders.append("Unknown")
    min_age = max_age = None
    if "AGE_Y" in reports.columns:
        ages = pd.to_numeric(reports["AGE_Y"], errors="coerce").dropna()
        if len(ages):
            min_age = ages.min()
            max_age = ages.max()
    first = last = None
    if "DATINTRECEIVED" in reports.columns:
        dates = parse_receipt_dates(reports["DATINTRECEIVED"]).dropna()
        if len(dates):
            first = dates.min()
            last = dates.max()
    return FilterOptions(genders, min_age, max_age, first, last)


def apply_filters(reports, report_drugs, reactions, criteria):
    keep = pd.Series(True, index=reports.index)

    if criteria.genders is not None:
        if "GENDER_ENG" not in reports.columns:
            raise ValueError("Cannot filter by gender: GENDER_ENG column is missing")
        keep &= gender_labels(reports["GENDER_ENG"]).isin(list(criteria.genders))

    if criteria.age_range is not None:
        if "AGE_Y" not in reports.columns:
            raise ValueError("Cannot filter by age: AGE_Y column is missing")
        low, high = criteria.age_range
        if low > high:
            raise ValueError("Invalid age range: minimum is greater than maximum")
        ages = pd.to_numeric(reports["AGE_Y"], errors="coerce")
        in_range = ages.between(low, high)
        if criteria.include_unknown_age:
            in_range |= ages.isna()
        keep &= in_range

    if criteria.date_range is not None:
        if "DATINTRECEIVED" not in reports.columns:
            raise ValueError("Cannot filter by date: DATINTRECEIVED column is missing")
        start = pd.Timestamp(criteria.date_range[0])
        end = pd.Timestamp(criteria.date_range[1])
        if start > end:
            raise ValueError("Invalid date range: start is after end")
        dates = parse_receipt_dates(reports["DATINTRECEIVED"])
        keep &= dates.between(start, end)

    report_ids = _canonical_ids(reports["REPORT_ID"])
    kept_ids = set(report_ids[keep].dropna())
    filtered_reports = reports[report_ids.isin(kept_ids)]
    filtered_drugs = report_drugs[_canonical_ids(report_drugs["REPORT_ID"]).isin(kept_ids)]
    filtered_reactions = reactions[_canonical_ids(reactions["REPORT_ID"]).isin(kept_ids)]

    return FilteredData(
        reports=filtered_reports,
        report_drugs=filtered_drugs,
        reactions=filtered_reactions,
        matched_reports=len(kept_ids),
        total_reports=report_ids.nunique(),
        is_empty=len(kept_ids) == 0,
    )
