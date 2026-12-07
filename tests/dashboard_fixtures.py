"""Small synthetic Canada Vigilance tables shared by the dashboard tests.

Column names follow the Canada Vigilance data structure. Unspecified fields are
left missing, which the analytical functions must treat as unknown.
"""

import csv
from pathlib import Path

import pandas as pd


INDICATORS = [
    "HOSP_REQUIRED",
    "LIFE_THREATENING",
    "DEATH",
    "DISABILITY",
    "CONGENITAL_ANOMALY",
    "OTHER_MEDICALLY_IMP_COND",
]
REPORT_COLUMNS = [
    "REPORT_ID",
    "REPORT_NO",
    "DATINTRECEIVED",
    "GENDER_ENG",
    "AGE_Y",
    "OUTCOME_ENG",
    "SERIOUSNESS_CODE",
    "SERIOUSNESS_ENG",
    *INDICATORS,
]


def reports_frame(*rows):
    return pd.DataFrame(list(rows), columns=REPORT_COLUMNS)


def drugs_frame(*pairs):
    return pd.DataFrame(list(pairs), columns=["REPORT_DRUG_ID", "REPORT_ID"])


def reactions_frame(*pairs):
    return pd.DataFrame(list(pairs), columns=["REACTION_ID", "REPORT_ID"])


def write_csv_dir(directory: Path, reports, report_drugs, reactions) -> Path:
    """Write the three frames as the CSV files expected by src.data_loader."""
    for name, frame in (("reports", reports), ("report_drugs", report_drugs),
                        ("reactions", reactions)):
        frame.to_csv(directory / f"{name}.csv", index=False, quoting=csv.QUOTE_MINIMAL)
    return directory
