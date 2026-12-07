"""US10: distinct-report product/reaction co-reporting, without causal claims."""

from dataclasses import dataclass
from numbers import Integral
from typing import Iterable

import pandas as pd

from .report_ids import normalize_report_ids

DRUG_COLUMNS = {"REPORT_ID", "DRUGNAME", "DRUGINVOLV_ENG"}
REACTION_COLUMNS = {"REPORT_ID", "PT_NAME_ENG"}

_ROLES = {"suspect": ("suspect",), "concomitant": ("concomitant",),
          "combined": ("suspect", "concomitant")}


@dataclass
class CoReportingSummary:
    """Ranked preferred terms among distinct reports for one selected product."""

    total_product_reports: int
    reports_with_ranked_reactions: int
    ranking: pd.DataFrame


def _require(frame: pd.DataFrame, required: set[str]) -> None:
    missing = sorted(required - set(frame.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")


def _valid_roles(involvement: str) -> tuple[str, ...]:
    if involvement not in _ROLES:
        raise ValueError("involvement must be suspect, concomitant, or combined")
    return _ROLES[involvement]


def _cohort(report_ids: Iterable) -> pd.Index:
    return pd.Index(normalize_report_ids(pd.Series(list(report_ids), dtype="object"))
                    .dropna().unique(), dtype=object)


def available_products(
    report_drugs: pd.DataFrame, *, involvement: str = "combined",
    report_ids: Iterable | None = None,
) -> list[str]:
    """Return distinct nonblank product labels for the eligible report cohort."""
    _require(report_drugs, DRUG_COLUMNS)
    roles = _valid_roles(involvement)
    ids = normalize_report_ids(report_drugs["REPORT_ID"])
    role = report_drugs["DRUGINVOLV_ENG"].astype("string").str.strip().str.casefold()
    names = report_drugs["DRUGNAME"].astype("string").str.strip()
    eligible = ids.notna() & role.isin(roles) & names.notna() & names.ne("")
    if report_ids is not None:
        eligible &= ids.isin(_cohort(report_ids))
    choices = sorted(names.loc[eligible].unique(), key=lambda value: (value.casefold(), value))
    return list({value.casefold(): value for value in reversed(choices)}.values())[::-1]


def summarize_co_reporting(
    report_drugs: pd.DataFrame, reactions: pd.DataFrame, *, product: str | None,
    involvement: str = "combined", report_ids: Iterable | None = None,
    top_n: int | None = None,
) -> CoReportingSummary:
    """Count distinct reports containing the product and each reaction term.

    Percentages use all eligible reports containing the selected product,
    including reports without named reactions. A report can contribute to
    multiple terms. Product/role matching is trimmed and case-insensitive;
    reaction labels are trimmed and retained as supplied. Combined involvement
    includes suspect and concomitant roles, with overlapping IDs counted once.
    """
    _require(report_drugs, DRUG_COLUMNS)
    _require(reactions, REACTION_COLUMNS)
    roles = _valid_roles(involvement)
    if top_n is not None and (isinstance(top_n, bool) or
                              not isinstance(top_n, Integral) or top_n <= 0):
        raise ValueError("top_n must be a positive integer or None")
    if product is not None and not isinstance(product, str):
        raise ValueError("product must be a string or None")

    ids = normalize_report_ids(report_drugs["REPORT_ID"])
    role = report_drugs["DRUGINVOLV_ENG"].astype("string").str.strip().str.casefold()
    names = report_drugs["DRUGNAME"].astype("string").str.strip()
    eligible = ids.notna() & role.isin(roles) & names.notna() & names.ne("")
    if report_ids is not None:
        eligible &= ids.isin(_cohort(report_ids))
    target = (product or "").strip().casefold()
    selected = pd.Index(ids.loc[eligible & names.str.casefold().eq(target).fillna(False)]
                        .dropna().unique(), dtype=object)

    reaction_ids = normalize_report_ids(reactions["REPORT_ID"])
    terms = reactions["PT_NAME_ENG"].astype("string").str.strip()
    matched = reaction_ids.isin(selected) & terms.notna() & terms.ne("")
    pairs = pd.DataFrame({"id": reaction_ids.loc[matched],
                          "preferred_term": terms.loc[matched]})
    counts = (pairs.groupby("preferred_term")["id"].nunique()
              .rename("report_count").reset_index()
              .sort_values(["report_count", "preferred_term"], ascending=[False, True])
              .reset_index(drop=True))
    counts.insert(0, "rank", range(1, len(counts) + 1))
    counts["percent"] = counts["report_count"] / len(selected) * 100 if len(selected) else 0.0
    counts["denominator"] = len(selected)
    return CoReportingSummary(
        total_product_reports=len(selected),
        reports_with_ranked_reactions=int(pairs["id"].nunique()),
        ranking=counts.head(top_n) if top_n is not None else counts,
    )
