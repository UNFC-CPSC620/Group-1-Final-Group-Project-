
import pandas as pd
from numbers import Integral


def _normalize_report_ids(values: pd.Series) -> pd.Series:
    """
    Preserve REPORT_ID values as nullable strings.

    Valid IDs must be positive integer identifiers.
    Invalid, missing, zero, negative, decimal and malformed IDs
    are converted to pd.NA.

    Integer values are converted directly to strings to avoid
    floating-point precision loss.
    """

    normalized_values = []

    for value in values:
        if pd.isna(value) or isinstance(value, bool):
            normalized_values.append(pd.NA)
            continue

        if isinstance(value, Integral):
            text = str(value)

        elif isinstance(value, str):
            text = value.strip()

        else:
            # Do not convert floating-point identifiers because
            # their original precision may already have been lost.
            normalized_values.append(pd.NA)
            continue

        if (
            text.isdigit()
            and any(character != "0" for character in text)
        ):
            normalized_values.append(text)
        else:
            normalized_values.append(pd.NA)

    return pd.Series(
        pd.array(normalized_values, dtype="string"),
        index=values.index,
        name=values.name
    )


def _clean_text_column(values: pd.Series) -> pd.Series:
    """
    Trim whitespace from string values and convert empty strings
    to missing values without modifying non-string values.
    """

    cleaned_values = []

    for value in values:
        if isinstance(value, str):
            value = value.strip()

            if value == "":
                value = pd.NA

        cleaned_values.append(value)

    return pd.Series(
        cleaned_values,
        index=values.index,
        name=values.name,
        dtype="object"
    )


def _validate_age(values: pd.Series) -> pd.Series:
    """
    Convert AGE to nullable numeric values.

    Non-numeric and negative ages become pd.NA.
    Valid ages are preserved as numeric values.
    """

    age = pd.to_numeric(values, errors="coerce")

    age = age.mask(age < 0)

    return age.astype("Float64")


def _validate_dates(values: pd.Series) -> pd.Series:
    """
    Convert DATINTRECEIVED to datetime.

    Invalid dates and missing values become NaT.
    Original input values remain unchanged in the source DataFrame.
    """

    return pd.to_datetime(
        values,
        errors="coerce"
    )


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean a DataFrame without modifying the original.

    Operations:
    - Validate the input.
    - Normalize column names while preserving capitalization.
    - Reject duplicate and ambiguous column names.
    - Preserve REPORT_ID as a nullable string before other operations.
    - Trim whitespace from text values.
    - Convert blank strings to missing values.
    - Validate AGE as a non-negative numeric value.
    - Validate DATINTRECEIVED as a datetime value.
    - Convert invalid values to missing values without dropping rows.
    - Remove duplicate rows.
    - Reset the index.

    Invalid-value policy:
    - Invalid REPORT_ID values become pd.NA.
    - Invalid or negative AGE values become pd.NA.
    - Invalid DATINTRECEIVED values become NaT.
    - Missing and invalid values do not cause rows to be removed.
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

    # Reject duplicate or ambiguous column names.
    normalized_keys = pd.Index(
        [column.casefold() for column in cleaned.columns]
    )

    if normalized_keys.duplicated().any():
        duplicates = cleaned.columns[
            normalized_keys.duplicated(keep=False)
        ].tolist()

        raise ValueError(
            "Duplicate or ambiguous column names after normalization: "
            f"{duplicates}"
        )

    # Preserve REPORT_ID before any operation that could infer floats.
    if "REPORT_ID" in cleaned.columns:
        cleaned["REPORT_ID"] = _normalize_report_ids(
            cleaned["REPORT_ID"]
        )

    # Clean text columns without modifying REPORT_ID.
    for column in cleaned.columns:

        if column == "REPORT_ID":
            continue

        if (
            pd.api.types.is_object_dtype(cleaned[column])
            or isinstance(cleaned[column].dtype, pd.StringDtype)
        ):
            cleaned[column] = _clean_text_column(
                cleaned[column]
            )

    # Validate AGE when present.
    if "AGE" in cleaned.columns:
        cleaned["AGE"] = _validate_age(
            cleaned["AGE"]
        )

    # Validate DATINTRECEIVED when present.
    if "DATINTRECEIVED" in cleaned.columns:
        cleaned["DATINTRECEIVED"] = _validate_dates(
            cleaned["DATINTRECEIVED"]
        )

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
