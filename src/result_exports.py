"""CSV exports of aggregated dashboard results (US12)."""

import pandas as pd


def export_tables(overview, outcomes, filters):
    summary_rows = [
        ("Distinct reports", str(overview.total_reports)),
        ("Drug records", str(overview.drug_records)),
        ("Reaction records", str(overview.reaction_records)),
        ("Drug records per report", f"{overview.drugs_per_report:.2f}"),
        ("Reaction records per report", f"{overview.reactions_per_report:.2f}"),
    ]
    if overview.first_received is not None:
        summary_rows.append(("First initial receipt date", overview.first_received.strftime("%Y-%m-%d")))
        summary_rows.append(("Last initial receipt date", overview.last_received.strftime("%Y-%m-%d")))
    for name, value in filters.items():
        summary_rows.append((f"Filter: {name}", str(value)))

    tables = {}
    tables["summary"] = pd.DataFrame(summary_rows, columns=["Measure", "Value"])

    c = overview.seriousness.classification
    tables["seriousness_classification"] = pd.DataFrame({
        "Seriousness": c["seriousness"],
        "Distinct reports": c["count"],
        "Percent of reports": c["percent"].round(2),
    })

    i = overview.seriousness.indicators
    tables["seriousness_criteria"] = pd.DataFrame({
        "Seriousness criterion": i["indicator"],
        "Reports meeting criterion": i["positive_count"],
        "Percent of reports": i["positive_percent"].round(2),
    })

    a = overview.association
    tables["report_association"] = pd.DataFrame({
        "Report association": a["association"],
        "Distinct reports": a["reports"],
    })

    if outcomes is not None:
        o = outcomes.table
        tables["patient_outcomes"] = pd.DataFrame({
            "Patient outcome": o["outcome"],
            "Distinct reports": o["reports"],
            "Percent of reports": o["percent"].round(2),
            "Percent of known outcomes": o["percent_of_known"].round(2),
        })
    return tables


def to_csv_bytes(frame):
    return frame.to_csv(index=False).encode("utf-8")


def combined_csv_bytes(tables):
    rows = []
    for key, frame in tables.items():
        title = key.replace("_", " ").capitalize()
        category = frame.columns[0]
        for _, row in frame.iterrows():
            for measure in frame.columns[1:]:
                rows.append((title, row[category], measure, row[measure]))
    combined = pd.DataFrame(rows, columns=["Table", "Category", "Measure", "Value"])
    return to_csv_bytes(combined)
