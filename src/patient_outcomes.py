"""Patient outcome summary for the dashboard (US11).

Each distinct report contributes exactly one outcome category, so counts and
percentages are report-level and comparable with the rest of the dashboard.
"""

from dataclasses import dataclass

import pandas as pd

from src.seriousness import _canonical_ids  # shared ID rules; see issue #49

OUTCOME_COLUMN = "OUTCOME_ENG"
UNKNOWN = "Unknown"            # reported as unknown, or conflicting across duplicate rows
NOT_REPORTED = "Not reported"  # no outcome recorded at all
_UNCLASSIFIED = (UNKNOWN, NOT_REPORTED)


@dataclass
class OutcomeSummary:
    """Report-level outcome table with columns outcome, reports, percent,
    percent_of_known and denominator."""

    table: pd.DataFrame
    total_reports: int
    invalid_id_rows: int


def _require_columns(reports: pd.DataFrame) -> None:
    missing = sorted({"REPORT_ID", OUTCOME_COLUMN}.difference(reports.columns))
    if missing:
        raise ValueError(f"Missing required column: {', '.join(missing)}")


def _report_outcomes(ids: pd.Series, outcomes: pd.Series) -> pd.Series:
    """Return one outcome label per distinct report ID (vectorized groupby)."""
    text = outcomes.astype("string").str.strip()
    text = text.mask(text.eq("").fillna(True))
    rows = pd.DataFrame({"id": ids, "label": text, "key": text.str.casefold()})

    known = rows.dropna(subset=["key"])
    per_report = known.groupby("id", sort=False).agg(label=("label", "first"),
                                                     variants=("key", "nunique"),
                                                     key=("key", "first"))
    labels = per_report["label"].mask((per_report["variants"] > 1)
                                      | per_report["key"].eq("unknown"), UNKNOWN)
    all_ids = pd.Index(rows["id"].unique())
    return labels.reindex(all_ids).fillna(NOT_REPORTED)


def _outcome_table(labels: pd.Series) -> pd.DataFrame:
    total = len(labels)
    counts = labels.value_counts()
    known = counts.drop(list(_UNCLASSIFIED), errors="ignore").sort_values(
        ascending=False, kind="stable")
    ordered = pd.concat([known, counts.reindex(list(_UNCLASSIFIED), fill_value=0)])

    table = pd.DataFrame({"outcome": ordered.index.astype(str),
                          "reports": ordered.to_numpy(dtype=int)})
    table["percent"] = table["reports"] * 100 / total if total else 0.0
    known_total = int(known.sum())
    share = table["reports"] * 100 / known_total if known_total else 0.0
    table["percent_of_known"] = pd.Series(share, index=table.index).where(
        ~table["outcome"].isin(_UNCLASSIFIED))
    table["denominator"] = total
    return table


def summarize_outcomes(reports: pd.DataFrame) -> OutcomeSummary:
    """Summarize OUTCOME_ENG by distinct valid REPORT_ID without modifying input.

    Labels are trimmed and compared case-insensitively. A report whose rows
    carry one known outcome gets that outcome; missing rows do not override a
    known value. Conflicting outcomes, or an explicit "Unknown", become
    Unknown. Reports with no outcome at all are "Not reported". `percent` uses
    every distinct report; `percent_of_known` uses only reports with a known
    outcome and is empty for the two unclassified categories. Known outcomes
    are ordered by frequency, followed by Unknown and Not reported. Raise
    ValueError if REPORT_ID or OUTCOME_ENG is missing.
    """
    _require_columns(reports)
    ids = _canonical_ids(reports["REPORT_ID"])
    valid = ids.notna()
    labels = _report_outcomes(ids[valid], reports.loc[valid, OUTCOME_COLUMN])
    return OutcomeSummary(table=_outcome_table(labels), total_reports=len(labels),
                          invalid_id_rows=int((~valid).sum()))
