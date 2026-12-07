"""Shared parser for unambiguous initial report receipt dates."""

import pandas as pd

_DATE_FORMATS = (
    (r"[0-9]{2}-[A-Za-z]{3}-[0-9]{2}", "%d-%b-%y"),
    (r"[0-9]{2}-[A-Za-z]{3}-[0-9]{4}", "%d-%b-%Y"),
    (r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,9})?)?)?", "ISO8601"),
)


def parse_receipt_dates(values: pd.Series, *, normalize: bool = True) -> pd.Series:
    """Accept source English-month dates and calendar ISO dates/times.

    Invalid or ambiguous text is missing. Preserve timestamps during cleaning;
    normalize to days for comparisons and reporting-period calculations.
    """
    text = values.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=values.index, name=values.name, dtype="datetime64[ns]")
    for pattern, fmt in _DATE_FORMATS:
        mask = text.str.fullmatch(pattern, na=False)
        parsed.loc[mask] = pd.to_datetime(text.loc[mask], format=fmt, errors="coerce")
    return parsed.dt.normalize() if normalize else parsed
