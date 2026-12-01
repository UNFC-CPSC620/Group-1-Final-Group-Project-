"""Validate keys and relationships in Canada Vigilance datasets."""

from typing import TypedDict

import pandas as pd


class ValidationIssue(TypedDict):
    table: str
    column: str
    kind: str
    count: int


class ValidationSummary(TypedDict):
    issues: list[ValidationIssue]
    reports_with_drugs_and_reactions: int


def validate_datasets(
    reports: pd.DataFrame,
    report_drugs: pd.DataFrame,
    reactions: pd.DataFrame,
) -> ValidationSummary:
    """Summarize key problems and count shared report IDs without changing inputs."""
    issues: list[ValidationIssue] = []
    primary_keys = (
        ("reports", reports, "REPORT_ID"),
        ("report_drugs", report_drugs, "REPORT_DRUG_ID"),
        ("reactions", reactions, "REACTION_ID"),
    )
    for table, frame, column in primary_keys:
        keys = frame[column]
        missing = keys.isna()
        duplicates = keys.duplicated(keep=False) & ~missing
        _record_issue(issues, table, column, "missing_primary_key", int(missing.sum()))
        _record_issue(issues, table, column, "duplicate_primary_key", int(duplicates.sum()))

    report_ids = pd.Index(reports["REPORT_ID"].dropna().unique())
    shared_report_ids = report_ids
    for table, frame in (("report_drugs", report_drugs), ("reactions", reactions)):
        foreign_keys = frame["REPORT_ID"]
        missing = foreign_keys.isna()
        matches = foreign_keys.isin(report_ids)
        orphans = ~missing & ~matches
        _record_issue(issues, table, "REPORT_ID", "missing_foreign_key", int(missing.sum()))
        _record_issue(issues, table, "REPORT_ID", "orphan_foreign_key", int(orphans.sum()))
        shared_report_ids = shared_report_ids.intersection(foreign_keys[matches].unique())

    return {
        "issues": issues,
        "reports_with_drugs_and_reactions": len(shared_report_ids),
    }


def _record_issue(
    issues: list[ValidationIssue], table: str, column: str, kind: str, count: int
) -> None:
    if count:
        issues.append({"table": table, "column": column, "kind": kind, "count": count})
