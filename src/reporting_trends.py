"""Analyze reporting activity by the initial report receipt date."""
from dataclasses import dataclass

import pandas as pd


@dataclass
class ReportingTrendSummary:
    total_reports: int
    input_rows: int
    invalid_id_rows: int
    duplicate_id_rows: int
    missing_date_rows: int
    invalid_date_rows: int
    undated_reports: int
    conflicting_date_reports: int
    excluded_period_reports: int
    selected_reports: int
    monthly: pd.DataFrame
    annual: pd.DataFrame


def _normalize_ids(values: pd.Series) -> pd.Series:
    text = values.astype("string").str.strip()
    valid = text.str.fullmatch(r"[+]?[0-9]+(?:\.0+)?", na=False)
    canonical = (text.str.replace(r"^\+", "", regex=True)
                 .str.replace(r"\.0+$", "", regex=True)
                 .str.lstrip("0"))
    return canonical.where(valid & canonical.ne("").fillna(False))


def _parse_dates(values: pd.Series) -> pd.Series:
    """Accept the provided English month style and unambiguous ISO dates/times."""
    text = values.astype("string").str.strip()
    result = pd.Series(pd.NaT, index=text.index, dtype="datetime64[ns]")
    short = text.str.fullmatch(r"[0-9]{2}-[A-Za-z]{3}-[0-9]{2}", na=False)
    long = text.str.fullmatch(r"[0-9]{2}-[A-Za-z]{3}-[0-9]{4}", na=False)
    iso = text.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T ][0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:\.[0-9]{1,9})?)?)?", na=False)
    result.loc[short] = pd.to_datetime(text.loc[short], format="%d-%b-%y", errors="coerce")
    result.loc[long] = pd.to_datetime(text.loc[long], format="%d-%b-%Y", errors="coerce")
    result.loc[iso] = pd.to_datetime(text.loc[iso], format="ISO8601", errors="coerce")
    return result.dt.normalize()


def _bound(value, name):
    if value is None:
        return None
    parsed = _parse_dates(pd.Series([value])).iloc[0]
    if pd.isna(parsed):
        raise ValueError(f"{name} must be a valid unambiguous date")
    return parsed


def summarize_reporting_trends(
    reports: pd.DataFrame, *, start_date=None, end_date=None
) -> ReportingTrendSummary:
    """Count distinct reports by DATINTRECEIVED, with optional inclusive dates.

    Undated reports and reports with inconsistent valid initial receipt dates
    are excluded from temporal totals and reported separately. Infer missing
    bounds from observed dates; fill all months within the selected period.
    """
    missing = sorted({"REPORT_ID", "DATINTRECEIVED"} - set(reports.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    start = _bound(start_date, "start_date")
    end = _bound(end_date, "end_date")
    if start is not None and end is not None and start > end:
        raise ValueError("start_date must not follow end_date")

    ids = _normalize_ids(reports["REPORT_ID"])
    valid_ids = ids.notna()
    dates = reports.loc[valid_ids, "DATINTRECEIVED"].reset_index(drop=True)
    text = dates.astype("string").str.strip()
    date_missing = text.isna() | text.eq("").fillna(False)
    parsed = _parse_dates(dates)
    data = pd.DataFrame({"id": ids.loc[valid_ids].reset_index(drop=True), "date": parsed})
    total = data["id"].nunique()
    valid_dates = data.dropna(subset=["date"])
    distinct_dates = valid_dates.groupby("id")["date"].nunique()
    conflicting = distinct_dates.gt(1)
    undated = total - len(distinct_dates)
    selected = valid_dates.loc[valid_dates["id"].isin(distinct_dates[~conflicting].index)]
    selected = selected.drop_duplicates("id")["date"]
    dated_total = len(selected)

    lower = start if start is not None else selected.min()
    upper = end if end is not None else selected.max()
    if pd.isna(lower) or pd.isna(upper) or lower > upper:
        months = pd.PeriodIndex([], freq="M")
        selected = selected.iloc[0:0]
    else:
        months = pd.period_range(lower, upper, freq="M")
        selected = selected.loc[selected.ge(lower) & selected.le(upper)]
    counts = selected.dt.to_period("M").value_counts().reindex(months, fill_value=0)
    monthly = pd.DataFrame({"month_start": months.to_timestamp(),
                            "year": months.year, "month": months.month,
                            "report_count": counts.to_numpy(dtype=int)})
    prior = monthly["report_count"].shift()
    monthly["mom_percent"] = (monthly["report_count"] - prior) / prior.where(prior.gt(0)) * 100
    annual = monthly.groupby("year", as_index=False)["report_count"].sum()
    return ReportingTrendSummary(
        total_reports=int(total),
        input_rows=len(reports),
        invalid_id_rows=int((~valid_ids).sum()),
        duplicate_id_rows=len(data) - int(total),
        missing_date_rows=int(date_missing.sum()),
        invalid_date_rows=int((parsed.isna() & ~date_missing).sum()),
        undated_reports=int(undated),
        conflicting_date_reports=int(conflicting.sum()),
        excluded_period_reports=dated_total - len(selected),
        selected_reports=len(selected),
        monthly=monthly,
        annual=annual,
    )
