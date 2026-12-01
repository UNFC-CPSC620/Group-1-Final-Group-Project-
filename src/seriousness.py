"""Report-level seriousness summaries for filtered or complete Canada Vigilance data."""

from dataclasses import dataclass

import pandas as pd


INDICATOR_LABELS = {
    "HOSP_REQUIRED": "Hospitalization required",
    "LIFE_THREATENING": "Life-threatening",
    "DEATH": "Death",
    "DISABILITY": "Disability",
    "CONGENITAL_ANOMALY": "Congenital anomaly",
    "OTHER_MEDICALLY_IMP_COND": "Other medically important condition",
}
_REQUIRED_COLUMNS = {"REPORT_ID", "SERIOUSNESS_CODE", "SERIOUSNESS_ENG", *INDICATOR_LABELS}
_CODE_ONE = r"0*1(?:\.0+)?"
_CODE_TWO = r"0*2(?:\.0+)?"


@dataclass
class SeriousnessSummary:
    """Dashboard-ready counts, percentages and report-ID quality diagnostics."""

    total_reports: int
    invalid_id_rows: int
    duplicate_id_rows: int
    classification: pd.DataFrame
    indicators: pd.DataFrame


def _normalized_text(values: pd.Series) -> pd.Series:
    return values.astype("string").str.strip().str.casefold()


def _canonical_ids(values: pd.Series) -> pd.Series:
    """Accept positive integer IDs without round-tripping through a float."""
    text = _normalized_text(values)
    valid = text.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)
    canonical = (
        text.str.replace(r"^\+", "", regex=True)
        .str.replace(r"\.0+$", "", regex=True)
        .str.lstrip("0")
    )
    return canonical.where(valid & canonical.ne("").fillna(False))


def _evidence_counts(positive: pd.Series, negative: pd.Series) -> tuple[int, int, int]:
    """Resolve report-level evidence: both or neither recognized means unknown."""
    yes = int((positive & ~negative).sum())
    no = int((negative & ~positive).sum())
    return yes, no, len(positive) - yes - no


def _percent(count: int, denominator: int) -> float:
    return count * 100 / denominator if denominator else 0.0


def summarize_seriousness(reports: pd.DataFrame) -> SeriousnessSummary:
    """Summarize distinct positive integer REPORT_IDs without modifying input.

    Seriousness codes 01/02 mean Serious/Not Serious, and matching English
    labels are also accepted. Indicator codes 1/2 mean positive/negative;
    yes/no and true/false are accepted for cleaned data. Missing/unrecognized
    values do not create evidence. If known evidence conflicts across codes,
    labels or duplicate rows, the affected classification/indicator is Unknown.
    Every percentage uses all distinct valid reports in the supplied frame;
    zero denominators produce zero percentages. Indicators can overlap.
    """
    missing = sorted(_REQUIRED_COLUMNS.difference(reports.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    ids = _canonical_ids(reports["REPORT_ID"])
    valid = ids.notna()
    data = reports.loc[valid, list(_REQUIRED_COLUMNS)].reset_index(drop=True)
    codes = _normalized_text(data["SERIOUSNESS_CODE"])
    labels = _normalized_text(data["SERIOUSNESS_ENG"])

    # Aggregate all seven criteria in a single report-level groupby, rather
    # than repeatedly building and grouping temporary frames for each criterion.
    evidence = pd.DataFrame({
        "id": ids.loc[valid].reset_index(drop=True),
        "serious": codes.str.fullmatch(_CODE_ONE, na=False) | labels.eq("serious").fillna(False),
        "nonserious": codes.str.fullmatch(_CODE_TWO, na=False) | labels.eq("not serious").fillna(False),
    })
    for column in INDICATOR_LABELS:
        values = _normalized_text(data[column])
        evidence[f"{column}_yes"] = values.str.fullmatch(f"{_CODE_ONE}|yes|true", na=False)
        evidence[f"{column}_no"] = values.str.fullmatch(f"{_CODE_TWO}|no|false", na=False)

    grouped = evidence.groupby("id", sort=False).any()
    total = len(grouped)
    class_counts = _evidence_counts(grouped["serious"], grouped["nonserious"])
    classification = pd.DataFrame({
        "seriousness": ["Serious", "Not Serious", "Unknown"],
        "count": class_counts,
        "percent": [_percent(count, total) for count in class_counts],
        "denominator": total,
    })

    rows = []
    for column, label in INDICATOR_LABELS.items():
        counts = _evidence_counts(grouped[f"{column}_yes"], grouped[f"{column}_no"])
        status_counts = dict(zip(("positive", "negative", "unknown"), counts))
        rows.append({
            "column": column,
            "indicator": label,
            **{f"{status}_count": count for status, count in status_counts.items()},
            **{f"{status}_percent": _percent(count, total) for status, count in status_counts.items()},
            "denominator": total,
        })
    return SeriousnessSummary(
        total_reports=total,
        invalid_id_rows=int((~valid).sum()),
        duplicate_id_rows=len(data) - total,
        classification=classification,
        indicators=pd.DataFrame(rows),
    )
