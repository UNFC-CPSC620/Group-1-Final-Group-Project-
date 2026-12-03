
import re
import pandas as pd


def _normalize_report_ids(values: pd.Series) -> pd.Series:
    """Normalize positive integer report IDs without float conversion."""
    text = values.astype("string").str.strip()

    valid = text.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)

    normalized = (
        text.str.replace(r"^\+", "", regex=True)
        .str.replace(r"\.0+$", "", regex=True)
        .str.lstrip("0")
    )

    return normalized.where(
        valid & normalized.ne("").fillna(False)
    )


def _clean_drug_names(values: pd.Series) -> pd.Series:
    """Convert labels to strings, trim whitespace and exclude blanks."""
    names = values.astype("string").str.strip()
    return names.mask(names.eq(""))


def analyze_drug_involvement(report_drugs: pd.DataFrame) -> dict:
    """
    Summarize suspect and concomitant drug involvement.

    Only rows with valid positive integer REPORT_ID values are included.

    Rows with missing or blank drug names are excluded from drug-name
    lists, but still contribute to role-level distinct report counts
    when their REPORT_ID and drug role are valid.
    """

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

    data["_NORMALIZED_REPORT_ID"] = _normalize_report_ids(
        data["REPORT_ID"]
    )

    data["_DRUG_ROLE"] = (
        data["DRUGINVOLV_ENG"]
        .astype("string")
        .str.strip()
        .str.casefold()
    )

    data["_CLEAN_DRUGNAME"] = _clean_drug_names(
        data["DRUGNAME"]
    )

    # Exclude rows with invalid report IDs.
    data = data[data["_NORMALIZED_REPORT_ID"].notna()]

    suspect_data = data[data["_DRUG_ROLE"] == "suspect"]
    concomitant_data = data[data["_DRUG_ROLE"] == "concomitant"]

    suspect_drugs = sorted(
        suspect_data["_CLEAN_DRUGNAME"]
        .dropna()
        .unique()
        .tolist()
    )

    concomitant_drugs = sorted(
        concomitant_data["_CLEAN_DRUGNAME"]
        .dropna()
        .unique()
        .tolist()
    )

    return {
        "suspect_drugs": suspect_drugs,
        "concomitant_drugs": concomitant_drugs,
        "suspect_reports": int(
            suspect_data["_NORMALIZED_REPORT_ID"].nunique()
        ),
        "concomitant_reports": int(
            concomitant_data["_NORMALIZED_REPORT_ID"].nunique()
        )
    }
