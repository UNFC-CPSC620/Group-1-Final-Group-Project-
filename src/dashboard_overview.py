"""Report-level overview indicators for the dashboard landing page (US05)."""

from dataclasses import dataclass

import pandas as pd

from src.seriousness import SeriousnessSummary, summarize_seriousness


@dataclass
class DashboardOverview:
    total_reports: int
    drug_records: int
    reaction_records: int
    drugs_per_report: float
    reactions_per_report: float
    first_received: pd.Timestamp | None
    last_received: pd.Timestamp | None
    association: pd.DataFrame
    seriousness: SeriousnessSummary


def _ids(values):
    text = values.astype("string").str.strip()
    valid = text.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)
    canonical = (text.str.replace(r"^\+", "", regex=True)
                 .str.replace(r"\.0+$", "", regex=True)
                 .str.lstrip("0"))
    return canonical.where(valid & canonical.ne("").fillna(False))


def _dates(values):
    text = values.astype("string").str.strip()
    result = pd.Series(pd.NaT, index=text.index, dtype="datetime64[ns]")
    mask = text.str.fullmatch(r"[0-9]{2}-[A-Za-z]{3}-[0-9]{2}", na=False)
    result[mask] = pd.to_datetime(text[mask], format="%d-%b-%y", errors="coerce")
    mask = text.str.fullmatch(r"[0-9]{2}-[A-Za-z]{3}-[0-9]{4}", na=False)
    result[mask] = pd.to_datetime(text[mask], format="%d-%b-%Y", errors="coerce")
    mask = text.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}.*", na=False)
    result[mask] = pd.to_datetime(text[mask], format="ISO8601", errors="coerce")
    return result


def build_overview(reports, report_drugs, reactions):
    """Summarize the supplied tables using distinct report identifiers."""
    if "REPORT_ID" not in reports.columns:
        raise ValueError("reports is missing required column REPORT_ID")
    if "REPORT_ID" not in report_drugs.columns:
        raise ValueError("report_drugs is missing required column REPORT_ID")
    if "REPORT_ID" not in reactions.columns:
        raise ValueError("reactions is missing required column REPORT_ID")

    report_ids = set(_ids(reports["REPORT_ID"]).dropna())
    drug_ids = set(_ids(report_drugs["REPORT_ID"]).dropna()) & report_ids
    reaction_ids = set(_ids(reactions["REPORT_ID"]).dropna()) & report_ids
    total = len(report_ids)

    both = len(drug_ids & reaction_ids)
    drugs_only = len(drug_ids - reaction_ids)
    reactions_only = len(reaction_ids - drug_ids)
    neither = total - both - drugs_only - reactions_only
    association = pd.DataFrame({
        "association": ["Both drugs and reactions", "Drugs only", "Reactions only", "Neither"],
        "reports": [both, drugs_only, reactions_only, neither],
    })

    if total:
        drugs_per_report = len(report_drugs) / total
        reactions_per_report = len(reactions) / total
    else:
        drugs_per_report = 0
        reactions_per_report = 0

    first = None
    last = None
    if "DATINTRECEIVED" in reports.columns:
        dates = _dates(reports["DATINTRECEIVED"]).dropna()
        if len(dates):
            first = dates.min()
            last = dates.max()

    return DashboardOverview(
        total_reports=total,
        drug_records=len(report_drugs),
        reaction_records=len(reactions),
        drugs_per_report=drugs_per_report,
        reactions_per_report=reactions_per_report,
        first_received=first,
        last_received=last,
        association=association,
        seriousness=summarize_seriousness(reports),
    )
