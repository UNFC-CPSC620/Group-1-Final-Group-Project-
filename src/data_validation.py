"""Validate keys and relationships in Canada Vigilance datasets."""

from typing import Literal, TypedDict

import pandas as pd


_IssueKind = Literal[
    "missing_primary_key",
    "duplicate_primary_key",
    "missing_foreign_key",
    "orphan_foreign_key",
]


class ValidationIssue(TypedDict):
    """A key problem and its affected-row count within one table."""

    table: str
    column: str
    kind: _IssueKind
    count: int


class ValidationSummary(TypedDict):
    """Key problems and the distinct count of reports referenced by both child tables."""

    issues: list[ValidationIssue]
    reports_with_drugs_and_reactions: int


def validate_datasets(
    reports: pd.DataFrame,
    report_drugs: pd.DataFrame,
    reactions: pd.DataFrame,
) -> ValidationSummary:
    """Validate the key columns of three DataFrames without modifying them.

    Duplicate primary keys count every affected non-null row. Missing foreign
    keys are reported separately from non-null keys absent from reports.
    Each non-null report ID referenced by both child tables counts once.
    Raise ValueError if an input is missing required key columns.
    """
    child_tables = (
        ("report_drugs", report_drugs, "REPORT_DRUG_ID"),
        ("reactions", reactions, "REACTION_ID"),
    )
    tables = (("reports", reports, "REPORT_ID"), *child_tables)
    for table, frame, primary_key in tables:
        missing_columns = {primary_key, "REPORT_ID"}.difference(frame.columns)
        if missing_columns:
            missing_names = ", ".join(sorted(missing_columns))
            raise ValueError(f"{table} is missing required columns: {missing_names}")

    issues: list[ValidationIssue] = []
    for table, frame, column in tables:
        keys = frame[column]
        missing = keys.isna()
        duplicates = keys.duplicated(keep=False) & ~missing
        _record_issue(issues, table, column, "missing_primary_key", int(missing.sum()))
        _record_issue(issues, table, column, "duplicate_primary_key", int(duplicates.sum()))

    report_ids = pd.Index(reports["REPORT_ID"].dropna().unique())
    shared_report_ids = report_ids
    for table, frame, _ in child_tables:
        foreign_keys = frame["REPORT_ID"]
        missing = foreign_keys.isna()
        references_report = foreign_keys.isin(report_ids)
        orphans = ~missing & ~references_report
        _record_issue(issues, table, "REPORT_ID", "missing_foreign_key", int(missing.sum()))
        _record_issue(issues, table, "REPORT_ID", "orphan_foreign_key", int(orphans.sum()))
        shared_report_ids = shared_report_ids.intersection(
            foreign_keys[references_report].unique()
        )

    return {
        "issues": issues,
        "reports_with_drugs_and_reactions": len(shared_report_ids),
    }


def _record_issue(
    issues: list[ValidationIssue], table: str, column: str, kind: _IssueKind, count: int
) -> None:
    if count:
        issues.append({"table": table, "column": column, "kind": kind, "count": count})
