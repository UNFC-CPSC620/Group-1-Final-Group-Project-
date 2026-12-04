"""Patient outcome summary for the dashboard (US11)."""

from dataclasses import dataclass

import pandas as pd

from src.seriousness import _canonical_ids


@dataclass
class OutcomeSummary:
    table: pd.DataFrame
    total_reports: int
    invalid_id_rows: int


def summarize_outcomes(reports):
    if "OUTCOME_ENG" not in reports.columns:
        raise ValueError("Missing required column: OUTCOME_ENG")
    if "REPORT_ID" not in reports.columns:
        raise ValueError("Missing required column: REPORT_ID")

    ids = _canonical_ids(reports["REPORT_ID"])
    valid = ids.notna()
    text = reports["OUTCOME_ENG"].astype("string").str.strip()
    text = text.mask(text.eq("").fillna(True))
    data = pd.DataFrame({"id": ids[valid], "label": text[valid], "key": text[valid].str.casefold()})

    per_report = []
    for report_id, group in data.groupby("id", sort=False):
        known = group.dropna(subset=["key"])
        if len(known) == 0:
            per_report.append("Not reported")
        elif known["key"].nunique() > 1:
            per_report.append("Unknown")
        elif known["key"].iloc[0] == "unknown":
            per_report.append("Unknown")
        else:
            per_report.append(known["label"].iloc[0])

    counts = pd.Series(per_report, dtype="object").value_counts()
    total = len(per_report)
    known_counts = counts.drop(["Unknown", "Not reported"], errors="ignore")
    known_total = int(known_counts.sum())

    rows = []
    for outcome, n in known_counts.sort_values(ascending=False, kind="stable").items():
        rows.append((outcome, int(n)))
    rows.append(("Unknown", int(counts.get("Unknown", 0))))
    rows.append(("Not reported", int(counts.get("Not reported", 0))))

    table = pd.DataFrame(rows, columns=["outcome", "reports"])
    table["percent"] = table["reports"] * 100 / total if total else 0.0
    table["percent_of_known"] = [
        (n * 100 / known_total if known_total else 0.0) if o not in ("Unknown", "Not reported")
        else float("nan")
        for o, n in rows
    ]
    table["denominator"] = total
    return OutcomeSummary(table=table, total_reports=total, invalid_id_rows=int((~valid).sum()))
