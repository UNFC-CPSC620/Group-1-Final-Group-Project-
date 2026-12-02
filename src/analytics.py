
import pandas as pd


def analyze_drug_involvement(report_drugs: pd.DataFrame) -> dict:
    if not isinstance(report_drugs, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    required_columns = {
        "REPORT_ID",
        "DRUGNAME",
        "DRUGINVOLV_ENG"
    }

    missing_columns = required_columns.difference(report_drugs.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    data = report_drugs.copy(deep=True)

    drug_roles = (
        data["DRUGINVOLV_ENG"]
        .astype("string")
        .str.strip()
        .str.casefold()
    )

    suspect_data = data[drug_roles == "suspect"]
    concomitant_data = data[drug_roles == "concomitant"]

    suspect_drugs = sorted(
        suspect_data["DRUGNAME"].dropna().unique().tolist()
    )

    concomitant_drugs = sorted(
        concomitant_data["DRUGNAME"].dropna().unique().tolist()
    )

    return {
        "suspect_drugs": suspect_drugs,
        "concomitant_drugs": concomitant_drugs,
        "suspect_reports": suspect_data["REPORT_ID"].nunique(),
        "concomitant_reports": concomitant_data["REPORT_ID"].nunique()
    }
