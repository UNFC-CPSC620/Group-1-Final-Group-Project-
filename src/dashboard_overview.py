"""Report-level overview indicators for the dashboard landing page (US05).

Every count is based on distinct, valid REPORT_IDs so that the one-to-many
relationship between reports, drugs and reactions never inflates totals.
"""

from dataclasses import dataclass

import pandas as pd

# Reuse the identifier rules already reviewed in US04 rather than keeping a
# second copy; issue #49 tracks moving them into one shared helper.
from src.seriousness import SeriousnessSummary, _canonical_ids, summarize_seriousness

_ASSOCIATIONS = ("Both drugs and reactions", "Drugs only", "Reactions only", "Neither")
_DATE_FORMATS = (
    (r"[0-9]{2}-[A-Za-z]{3}-[0-9]{2}", "%d-%b-%y"),      # source style: 05-JAN-24
    (r"[0-9]{2}-[A-Za-z]{3}-[0-9]{4}", "%d-%b-%Y"),
    (r"[0-9]{4}-[0-9]{2}-[0-9]{2}.*", "ISO8601"),        # cleaned or exported data
)


@dataclass
class DashboardOverview:
    """Headline indicators for the overview page."""

    total_reports: int
    drug_records: int              # every row supplied, including unlinked rows
    reaction_records: int
    linked_drug_records: int       # rows whose REPORT_ID matches a known report
    linked_reaction_records: int
    drugs_per_report: float        # linked records / distinct reports
    reactions_per_report: float
    first_received: pd.Timestamp | None
    last_received: pd.Timestamp | None
    association: pd.DataFrame
    seriousness: SeriousnessSummary

    @property
    def unlinked_drug_records(self) -> int:
        return self.drug_records - self.linked_drug_records

    @property
    def unlinked_reaction_records(self) -> int:
        return self.reaction_records - self.linked_reaction_records


def parse_receipt_dates(values: pd.Series) -> pd.Series:
    """Parse DATINTRECEIVED strings; unrecognized or missing values become NaT."""
    text = values.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=text.index, dtype="datetime64[ns]")
    for pattern, fmt in _DATE_FORMATS:
        mask = text.str.fullmatch(pattern, na=False)
        parsed[mask] = pd.to_datetime(text[mask], format=fmt, errors="coerce")
    return parsed.dt.normalize()


def _require_report_id(**frames: pd.DataFrame) -> None:
    for name, frame in frames.items():
        if "REPORT_ID" not in frame.columns:
            raise ValueError(f"{name} is missing required column REPORT_ID")


def _distinct_ids(frame: pd.DataFrame) -> pd.Index:
    # Object dtype keeps isin on a hash table; Arrow-backed strings are much slower here.
    return pd.Index(_canonical_ids(frame["REPORT_ID"]).dropna().unique(), dtype=object)


def _child_links(frame: pd.DataFrame, report_ids: pd.Index) -> tuple[pd.Index, int]:
    """Normalize a child table's IDs once: its distinct IDs and its linked row count."""
    ids = _canonical_ids(frame["REPORT_ID"]).astype(object)
    return pd.Index(ids.dropna().unique(), dtype=object), int(ids.isin(report_ids).sum())


def _association_table(report_ids: pd.Index, drug_ids: pd.Index,
                       reaction_ids: pd.Index) -> pd.DataFrame:
    """Classify each known report once; child rows for unknown reports are ignored."""
    has_drug = report_ids.isin(drug_ids)
    has_reaction = report_ids.isin(reaction_ids)
    counts = [int((has_drug & has_reaction).sum()), int((has_drug & ~has_reaction).sum()),
              int((~has_drug & has_reaction).sum()), int((~has_drug & ~has_reaction).sum())]
    return pd.DataFrame({"association": _ASSOCIATIONS, "reports": counts})


def _receipt_range(reports: pd.DataFrame):
    if "DATINTRECEIVED" not in reports.columns:
        return None, None
    dates = parse_receipt_dates(reports["DATINTRECEIVED"]).dropna()
    return (dates.min(), dates.max()) if len(dates) else (None, None)


def build_overview(reports: pd.DataFrame, report_drugs: pd.DataFrame,
                   reactions: pd.DataFrame) -> DashboardOverview:
    """Summarize the supplied (complete or filtered) tables without modifying them.

    Raise ValueError if any table lacks REPORT_ID. Raw record totals keep
    every supplied row; linked totals keep only rows whose REPORT_ID matches a
    known report (orphan and missing keys are excluded). Averages divide
    linked records by distinct reports and are zero when there are no reports.
    """
    _require_report_id(reports=reports, report_drugs=report_drugs, reactions=reactions)
    report_ids = _distinct_ids(reports)
    total = len(report_ids)
    first, last = _receipt_range(reports)
    drug_ids, linked_drugs = _child_links(report_drugs, report_ids)
    reaction_ids, linked_reactions = _child_links(reactions, report_ids)

    return DashboardOverview(
        total_reports=total,
        drug_records=len(report_drugs),
        reaction_records=len(reactions),
        linked_drug_records=linked_drugs,
        linked_reaction_records=linked_reactions,
        drugs_per_report=linked_drugs / total if total else 0.0,
        reactions_per_report=linked_reactions / total if total else 0.0,
        first_received=first,
        last_received=last,
        association=_association_table(report_ids, drug_ids, reaction_ids),
        seriousness=summarize_seriousness(reports),
    )
