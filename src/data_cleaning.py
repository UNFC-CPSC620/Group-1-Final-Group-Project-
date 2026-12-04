import re
from datetime import date, datetime
from numbers import Integral

import pandas as pd


def _normalize_report_ids(values: pd.Series) -> pd.Series:
    """
    Preserve REPORT_ID values as nullable strings.

    Accept positive integer IDs, including strings such as
    '7', '+7', '0007', and '7.0', while preserving leading zeroes.

    Reject missing, zero, negative, malformed, Unicode-digit,
    and floating-point values.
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
            normalized_values.append(pd.NA)
            continue

        if not re.fullmatch(r"\+?[0-9]+(?:\.0+)?", text):
            normalized_values.append(pd.NA)
            continue

        if text.startswith("+"):
            text = text[1:]

        if "." in text:
            text = text.split(".", maxsplit=1)[0]

        if text and any(char != "0" for char in text):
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
    Trim whitespace and convert empty strings to missing values.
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

    Non-numeric, negative and infinite values become pd.NA.
    """

    age = pd.to_numeric(
        values,
        errors="coerce"
    ).astype("Float64")

    invalid = (
        (age < 0)
        | age.isin([float("inf"), float("-inf")])
    )

    return age.mask(invalid)


def _validate_dates(values: pd.Series) -> pd.Series:
    """
    Parse supported date formats.

    Supported formats:
    - YYYY-MM-DD
    - DD-MMM-YY
    - YYYY-MM-DD HH:MM:SS
    - YYYY-MM-DDTHH:MM:SS

    Invalid dates become NaT.
    """

    supported_formats = [
        "%Y-%m-%d",
        "%d-%b-%y",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S"
    ]

    parsed_values = []

    for value in values:
        if pd.isna(value):
            parsed_values.append(pd.NaT)
            continue

        if isinstance(value, (pd.Timestamp, datetime, date)):
            parsed_values.append(
                pd.to_datetime(value, errors="coerce")
            )
            continue

        if not isinstance(value, str):
            parsed_values.append(pd.NaT)
            continue

        text = value.strip()

        if not text:
            parsed_values.append(pd.NaT)
            continue

        parsed_date = pd.NaT

        for date_format in supported_formats:
            try:
                parsed_date = datetime.strptime(
                    text,
                    date_format
                )
                break
            except ValueError:
                continue

        parsed_values.append(parsed_date)

    return pd.Series(
        pd.to_datetime(parsed_values, errors="coerce"),
        index=values.index,
        name=values.name
    )


def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean a DataFrame without modifying the original.

    Operations:
    - Validate input.
    - Normalize column names while preserving capitalization.
    - Reject duplicate and ambiguous column names.
    - Preserve REPORT_ID as a nullable string.
    - Trim text values.
    - Convert empty strings to missing values.
    - Validate AGE.
    - Validate DATINTRECEIVED.
    - Preserve rows containing invalid or missing values.
    - Remove duplicate rows.
    - Reset the index.

    Invalid-value policy:
    - Invalid REPORT_ID values become pd.NA.
    - Invalid AGE values become pd.NA.
    - Invalid DATINTRECEIVED values become NaT.
    """

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Input must be a pandas DataFrame."
        )

    cleaned = df.copy(deep=True)

    cleaned.columns = (
        cleaned.columns.astype(str)
        .str.strip()
        .str.replace(r"\s+", "_", regex=True)
    )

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

    if "REPORT_ID" in cleaned.columns:
        cleaned["REPORT_ID"] = _normalize_report_ids(
            cleaned["REPORT_ID"]
        )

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

    if "AGE" in cleaned.columns:
        cleaned["AGE"] = _validate_age(
            cleaned["AGE"]
        )

    if "DATINTRECEIVED" in cleaned.columns:
        cleaned["DATINTRECEIVED"] = _validate_dates(
            cleaned["DATINTRECEIVED"]
        )

    cleaned = (
        cleaned
        .drop_duplicates()
        .reset_index(drop=True)
    )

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

    report_drugs_cleaned = clean_dataframe(
        report_drugs
    )

    reactions_cleaned = clean_dataframe(
        reactions
    )

    return (
        reports_cleaned,
        report_drugs_cleaned,
        reactions_cleaned
    )
