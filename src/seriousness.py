"""Report-level summaries for US04; these are not incidence or causal estimates."""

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


@dataclass
class SeriousnessSummary:
    total_reports: int
    invalid_id_rows: int
    duplicate_id_rows: int
    classification: pd.DataFrame
    indicators: pd.DataFrame


def summarize_seriousness(reports: pd.DataFrame) -> SeriousnessSummary:
    """Count distinct reports; contradictory evidence is classified as unknown."""
    required = {"REPORT_ID", "SERIOUSNESS_CODE", "SERIOUSNESS_ENG", *INDICATOR_LABELS}
    missing = sorted(required.difference(reports.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")

    # Normalize identifiers without converting strings through floating point.
    identifiers = reports["REPORT_ID"].astype("string").str.strip()
    valid = identifiers.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)
    identifiers = identifiers.str.replace(r"^\+", "", regex=True).str.replace(
        r"\.0+$", "", regex=True
    ).str.lstrip("0")
    valid &= identifiers.ne("").fillna(False)
    data = reports.loc[valid].copy()
    data["REPORT_ID"] = identifiers.loc[valid]
    n = data["REPORT_ID"].nunique()

    codes = data["SERIOUSNESS_CODE"].astype("string").str.strip()
    labels = data["SERIOUSNESS_ENG"].astype("string").str.strip().str.casefold()
    evidence = pd.DataFrame({
        "id": data["REPORT_ID"],
        "serious": codes.str.fullmatch(r"0*1(?:\.0+)?", na=False) | labels.eq("serious").fillna(False),
        "nonserious": codes.str.fullmatch(r"0*2(?:\.0+)?", na=False) | labels.eq("not serious").fillna(False),
    })
    evidence = evidence.groupby("id")[["serious", "nonserious"]].any()
    serious = int((evidence["serious"] & ~evidence["nonserious"]).sum())
    nonserious = int((evidence["nonserious"] & ~evidence["serious"]).sum())
    classification = pd.DataFrame({
        "seriousness": ["Serious", "Not Serious", "Unknown"],
        "count": [serious, nonserious, n - serious - nonserious],
    })
    classification["percent"] = classification["count"] * 100 / n if n else 0.0
    classification["denominator"] = n

    rows = []
    for column, label in INDICATOR_LABELS.items():
        values = data[column].astype("string").str.strip().str.casefold()
        evidence = pd.DataFrame({
            "id": data["REPORT_ID"],
            "positive": values.str.fullmatch(r"0*1(?:\.0+)?|yes|true", na=False),
            "negative": values.str.fullmatch(r"0*2(?:\.0+)?|no|false", na=False),
        })
        evidence = evidence.groupby("id")[["positive", "negative"]].any()
        positive = int((evidence["positive"] & ~evidence["negative"]).sum())
        negative = int((evidence["negative"] & ~evidence["positive"]).sum())
        unknown = n - positive - negative
        rows.append({
            "column": column,
            "indicator": label,
            "positive_count": positive,
            "negative_count": negative,
            "unknown_count": unknown,
            "positive_percent": positive * 100 / n if n else 0.0,
            "negative_percent": negative * 100 / n if n else 0.0,
            "unknown_percent": unknown * 100 / n if n else 0.0,
            "denominator": n,
        })
    return SeriousnessSummary(
        total_reports=n,
        invalid_id_rows=len(reports) - len(data),
        duplicate_id_rows=len(data) - n,
        classification=classification,
        indicators=pd.DataFrame(rows),
    )
