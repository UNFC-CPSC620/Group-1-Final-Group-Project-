"""CSV exports of aggregated dashboard results (US12).

Exports are built only from the summary tables the dashboard already shows,
so they contain no individual reports and automatically follow the filters
that produced those summaries.
"""

import pandas as pd

from src.dashboard_overview import DashboardOverview
from src.patient_outcomes import OutcomeSummary

# Export name -> display title. Shared by the combined CSV and the app's buttons.
TABLE_TITLES = {
    "summary": "Summary",
    "seriousness_classification": "Seriousness classification",
    "seriousness_criteria": "Seriousness criteria",
    "report_association": "Report association",
    "patient_outcomes": "Patient outcomes",
}
# Source column -> readable export column, in export order.
_COLUMN_SPECS = {
    "seriousness_classification": {"seriousness": "Seriousness",
                                   "count": "Distinct reports",
                                   "percent": "Percent of reports"},
    "seriousness_criteria": {"indicator": "Seriousness criterion",
                             "positive_count": "Reports meeting criterion",
                             "positive_percent": "Percent of reports"},
    "report_association": {"association": "Report association",
                           "reports": "Distinct reports"},
    "patient_outcomes": {"outcome": "Patient outcome",
                         "reports": "Distinct reports",
                         "percent": "Percent of reports",
                         "percent_of_known": "Percent of known outcomes"},
}
_DECIMALS = 2


def _readable(table: pd.DataFrame, name: str) -> pd.DataFrame:
    spec = _COLUMN_SPECS[name]
    frame = table[list(spec)].rename(columns=spec).reset_index(drop=True)
    percent_columns = [column for column in frame.columns if column.startswith("Percent")]
    frame[percent_columns] = frame[percent_columns].round(_DECIMALS)
    return frame


def _summary(overview: DashboardOverview, filters: dict) -> pd.DataFrame:
    rows = [
        ("Distinct reports", overview.total_reports),
        ("Drug records (linked to a report)", overview.linked_drug_records),
        ("Reaction records (linked to a report)", overview.linked_reaction_records),
        ("Unlinked drug rows", overview.unlinked_drug_records),
        ("Unlinked reaction rows", overview.unlinked_reaction_records),
        ("Drug records per report", f"{overview.drugs_per_report:.2f}"),
        ("Reaction records per report", f"{overview.reactions_per_report:.2f}"),
    ]
    if overview.first_received is not None:
        rows += [("First initial receipt date", f"{overview.first_received:%Y-%m-%d}"),
                 ("Last initial receipt date", f"{overview.last_received:%Y-%m-%d}")]
    rows += [(f"Filter: {name}", value) for name, value in filters.items()]
    # Values are stored as text so counts, dates and filter descriptions share a column.
    return pd.DataFrame([(measure, str(value)) for measure, value in rows],
                        columns=["Measure", "Value"])


def export_tables(overview: DashboardOverview, outcomes: OutcomeSummary | None,
                  filters: dict) -> dict[str, pd.DataFrame]:
    """Return readable aggregated tables keyed by export name.

    `filters` maps a filter name to a human-readable description of the
    current selection, recorded in the summary table so an exported file
    documents how it was produced. The outcome table is included only when
    outcomes are available. Percentages are rounded to two decimals.
    """
    sources = {
        "seriousness_classification": overview.seriousness.classification,
        "seriousness_criteria": overview.seriousness.indicators,
        "report_association": overview.association,
    }
    if outcomes is not None:
        sources["patient_outcomes"] = outcomes.table
    tables = {"summary": _summary(overview, filters)}
    tables.update({name: _readable(table, name) for name, table in sources.items()})
    return tables


def to_csv_bytes(frame: pd.DataFrame) -> bytes:
    """CSV without the index, UTF-8 with a BOM so Excel shows accents correctly."""
    return frame.to_csv(index=False).encode("utf-8-sig")


def combined_csv_bytes(tables: dict[str, pd.DataFrame]) -> bytes:
    """All tables in one long-format CSV: Table, Category, Measure, Value."""
    parts = []
    for name, frame in tables.items():
        # Rename the first column before melting: the summary table already uses
        # "Measure" and "Value" as its own column names.
        frame = frame.astype(object).rename(columns={frame.columns[0]: "Category"})
        long = frame.melt(id_vars="Category", var_name="_measure", value_name="_value")
        parts.append(long.rename(columns={"_measure": "Measure", "_value": "Value"})
                     .assign(Table=TABLE_TITLES[name]))
    combined = pd.concat(parts, ignore_index=True)[["Table", "Category", "Measure", "Value"]]
    return to_csv_bytes(combined)


def describe_filters(selection: dict) -> dict:
    """Human-readable filter settings, recorded inside every export."""
    description = {}
    if selection.get("genders") is not None:
        description["Gender"] = ", ".join(selection["genders"]) or "None selected"
    if selection.get("age_range") is not None:
        low, high = selection["age_range"]
        unknown = "included" if selection.get("include_unknown_age", True) else "excluded"
        description["Age (years)"] = f"{low}-{high}, unknown age {unknown}"
    if selection.get("date_range") is not None:
        start, end = selection["date_range"]
        undated = "included" if selection.get("include_undated", True) else "excluded"
        description["Initial receipt date"] = (f"{start} to {end}, "
                                               f"reports without a date {undated}")
    return description
