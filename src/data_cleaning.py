
import pandas as pd


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    if not isinstance(df, pd.DataFrame):
        raise TypeError("Input must be a pandas DataFrame.")

    cleaned = df.copy(deep=True)

    cleaned.columns = (
        cleaned.columns.astype(str)
        .str.strip()
        .str.replace(r"\s+", "_", regex=True)
    )

    if cleaned.columns.duplicated().any():
        duplicates = cleaned.columns[cleaned.columns.duplicated()].tolist()
        raise ValueError(f"Duplicate column names after normalization: {duplicates}")

    for column in cleaned.select_dtypes(include=["object", "string"]).columns:
        cleaned[column] = cleaned[column].map(
            lambda value: value.strip() if isinstance(value, str) else value
        )
        cleaned[column] = cleaned[column].replace("", pd.NA)

    if "REPORT_ID" in cleaned.columns:
        cleaned["REPORT_ID"] = cleaned["REPORT_ID"].astype("string")

    cleaned = cleaned.drop_duplicates().reset_index(drop=True)

    return cleaned


def clean_datasets(reports, report_drugs, reactions):
    return (
        clean_dataframe(reports),
        clean_dataframe(report_drugs),
        clean_dataframe(reactions),
    )
