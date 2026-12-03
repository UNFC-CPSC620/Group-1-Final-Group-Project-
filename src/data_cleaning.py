
import pandas as pd


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean a DataFrame without modifying the original.

    Operations:
    - Validate the input.
    - Remove leading and trailing spaces from column names.
    - Replace spaces in column names with underscores.
    - Reject duplicate column names after normalization.
    - Trim spaces from text values.
    - Convert empty strings to missing values.
    - Preserve REPORT_ID as a nullable string.
    - Remove duplicate rows.
    - Reset the index.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    cleaned = df.copy(deep=True)

    # Normalize column names while preserving capitalization.
    cleaned.columns = (
        cleaned.columns.astype(str)
        .str.strip()
        .str.replace(r"\s+", "_", regex=True)
    )

    # Reject duplicate column names after normalization.
    if cleaned.columns.duplicated().any():
        duplicates = cleaned.columns[
            cleaned.columns.duplicated()
        ].tolist()

        raise ValueError(
            f"Duplicate column names after normalization: {duplicates}"
        )

    # Clean text columns.
    for column in cleaned.select_dtypes(
        include=["object", "string"]
    ).columns:

        cleaned[column] = cleaned[column].map(
            lambda value: value.strip()
            if isinstance(value, str)
            else value
        )

        cleaned[column] = cleaned[column].replace("", pd.NA)

    # Preserve report identifiers as nullable strings.
    if "REPORT_ID" in cleaned.columns:
        cleaned["REPORT_ID"] = cleaned["REPORT_ID"].astype("string")

    # Remove duplicate rows and reset the index.
    cleaned = cleaned.drop_duplicates().reset_index(drop=True)

    return cleaned


def clean_datasets(reports, report_drugs, reactions):
    """
    Clean the three Canada Vigilance datasets.

    Returns:
        reports_cleaned,
        report_drugs_cleaned,
        reactions_cleaned
    """

    reports_cleaned = clean_dataframe(reports)
    report_drugs_cleaned = clean_dataframe(report_drugs)
    reactions_cleaned = clean_dataframe(reactions)

    return (
        reports_cleaned,
        report_drugs_cleaned,
        reactions_cleaned,
    )
