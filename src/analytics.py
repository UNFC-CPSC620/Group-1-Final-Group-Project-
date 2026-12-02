
import pandas as pd


def analyze_drug_involvement(report_drugs: pd.DataFrame) -> dict:
    if not isinstance(report_drugs, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    required_columns = {"REPORT_ID", "DRUGNAME", "DRUGINVOLV_ENG"}
    missing_columns = required_columns.difference(report_drugs.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    data = report_drugs[
        ["REPORT_ID", "DRUGNAME", "DRUGINVOLV_ENG"]
    ].copy()

    data["DRUGINVOLV_ENG"] = (
        data["DRUGINVOLV_ENG"]
        .astype("string")
        .str.strip()
        .str.casefold()
    )

    suspect = data[data["DRUGINVOLV_ENG"] == "suspect"]
    concomitant = data[data["DRUGINVOLV_ENG"] == "concomitant"]

    return {
        "suspect_drugs": sorted(suspect["DRUGNAME"].dropna().unique().tolist()),
        "concomitant_drugs": sorted(concomitant["DRUGNAME"].dropna().unique().tolist()),
        "suspect_reports": int(suspect["REPORT_ID"].nunique()),
        "concomitant_reports": int(concomitant["REPORT_ID"].nunique()),
    }
