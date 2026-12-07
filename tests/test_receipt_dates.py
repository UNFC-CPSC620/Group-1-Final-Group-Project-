"""One date policy across cleanup, filtering and reporting trends."""
import pandas as pd
from pandas.testing import assert_series_equal

from src.data_cleaning import clean_dataframe
from src.dashboard_overview import parse_receipt_dates
from src.reporting_trends import summarize_reporting_trends


def test_cleaning_and_analytics_share_date_policy():
    values = pd.Series(["05-JAN-24", "14-MAR-2025", "2025-04-15T14:30:59",
                        " 2024-02-29 ", "2025-02-29", "01/02/2025", "", None],
                       name="DATINTRECEIVED")
    raw = pd.DataFrame({"REPORT_ID": range(1, 9), "DATINTRECEIVED": values})
    cleaned = clean_dataframe(raw)
    assert cleaned["DATINTRECEIVED"].iloc[2] == pd.Timestamp("2025-04-15 14:30:59")
    assert_series_equal(parse_receipt_dates(values),
                        parse_receipt_dates(cleaned["DATINTRECEIVED"]))
    assert cleaned["DATINTRECEIVED"].notna().sum() == 4
    original = summarize_reporting_trends(raw)
    result = summarize_reporting_trends(cleaned)
    assert original.selected_reports == result.selected_reports == 4
    assert original.monthly.equals(result.monthly)
