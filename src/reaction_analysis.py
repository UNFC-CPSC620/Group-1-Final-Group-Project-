"""Report-level summaries of reported MedDRA preferred terms and organ classes."""
from dataclasses import dataclass
from numbers import Integral
from typing import Iterable

import pandas as pd


@dataclass
class ReactionSummary:
    """Dashboard-ready rankings and diagnostics for the selected report cohort."""

    total_reports: int
    reports_with_reactions: int
    input_rows: int
    invalid_id_rows: int
    excluded_cohort_rows: int
    included_reaction_rows: int
    missing_pt_rows: int
    missing_soc_rows: int
    unique_preferred_terms: int
    unique_system_organ_classes: int
    preferred_terms: pd.DataFrame
    system_organ_classes: pd.DataFrame


def _normalize_ids(values):
    text = values.astype("string").str.strip()
    valid = text.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)
    canonical = (text.str.replace(r"^\+", "", regex=True)
                 .str.replace(r"\.0+$", "", regex=True)
                 .str.lstrip("0"))
    return canonical.where(valid & canonical.ne("").fillna(False))


def summarize_reactions(
    reactions: pd.DataFrame,
    *,
    top_n: int | None = None,
    report_ids: Iterable | None = None,
) -> ReactionSummary:
    """Rank PT and SOC by distinct report count, not reaction-row count.

    With report_ids, percentages use the distinct valid IDs in that cohort
    (including reports without reactions). Otherwise they use the valid unique
    report IDs in the supplied reaction frame. Missing labels are excluded
    independently from PT/SOC rankings, not from the report denominator.
    """
    required = {"REPORT_ID", "PT_NAME_ENG", "SOC_NAME_ENG"}
    missing = sorted(required - set(reactions.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    if top_n is not None and (isinstance(top_n, bool) or
                              not isinstance(top_n, Integral) or top_n <= 0):
        raise ValueError("top_n must be a positive integer or None")

    ids = _normalize_ids(reactions["REPORT_ID"])
    valid = ids.notna()
    if report_ids is None:
        included = valid
        denominator = ids.nunique()
    else:
        cohort = _normalize_ids(pd.Series(list(report_ids), dtype="object")).dropna().unique()
        included = valid & ids.isin(cohort)
        denominator = len(cohort)
    data = reactions.loc[included, ["PT_NAME_ENG", "SOC_NAME_ENG"]].copy()
    data["id"] = ids.loc[included]
    pt = data["PT_NAME_ENG"].astype("string").str.strip()
    pt = pt.mask(pt.eq(""))
    soc = data["SOC_NAME_ENG"].astype("string").str.strip()
    soc = soc.mask(soc.eq(""))

    pt_counts = (pd.DataFrame({"id": data["id"], "preferred_term": pt})
                 .dropna(subset=["preferred_term"]).groupby("preferred_term")["id"]
                 .nunique().rename("report_count").reset_index()
                 .sort_values(["report_count", "preferred_term"], ascending=[False, True])
                 .reset_index(drop=True))
    pt_counts.insert(0, "rank", range(1, len(pt_counts) + 1))
    pt_counts["percent"] = pt_counts["report_count"] / denominator * 100 if denominator else 0.0
    pt_counts["denominator"] = denominator

    soc_counts = (pd.DataFrame({"id": data["id"], "system_organ_class": soc})
                  .dropna(subset=["system_organ_class"]).groupby("system_organ_class")["id"]
                  .nunique().rename("report_count").reset_index()
                  .sort_values(["report_count", "system_organ_class"], ascending=[False, True])
                  .reset_index(drop=True))
    soc_counts.insert(0, "rank", range(1, len(soc_counts) + 1))
    soc_counts["percent"] = soc_counts["report_count"] / denominator * 100 if denominator else 0.0
    soc_counts["denominator"] = denominator

    return ReactionSummary(
        total_reports=int(denominator),
        reports_with_reactions=int(data["id"].nunique()),
        input_rows=len(reactions),
        invalid_id_rows=int((~valid).sum()),
        excluded_cohort_rows=int((valid & ~included).sum()),
        included_reaction_rows=len(data),
        missing_pt_rows=int(pt.isna().sum()),
        missing_soc_rows=int(soc.isna().sum()),
        unique_preferred_terms=len(pt_counts),
        unique_system_organ_classes=len(soc_counts),
        preferred_terms=pt_counts.head(top_n) if top_n is not None else pt_counts,
        system_organ_classes=soc_counts.head(top_n) if top_n is not None else soc_counts,
    )
