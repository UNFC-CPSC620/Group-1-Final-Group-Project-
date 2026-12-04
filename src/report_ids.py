"""Shared normalization of report identifiers used across analytical modules."""
import pandas as pd


def normalize_report_ids(values: pd.Series) -> pd.Series:
    """Canonicalize valid positive integer identifiers without float coercion.

    Preserve the input index; invalid or nonpositive values become missing.
    Accept leading zeros, whitespace, optional plus signs, and integral decimals.
    """
    text = values.astype("string").str.strip()
    valid = text.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)
    canonical = (text.str.replace(r"^\+", "", regex=True)
                 .str.replace(r"\.0+$", "", regex=True)
                 .str.lstrip("0"))
    return canonical.where(valid & canonical.ne("").fillna(False))
