"""US09 acceptance tests for a report-level monthly and annual time series."""
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal


def reports(*rows):
    return pd.DataFrame(rows, columns=["REPORT_ID", "DATINTRECEIVED"])


def summarize(data, **kwargs):
    from src.reporting_trends import summarize_reporting_trends

    return summarize_reporting_trends(data, **kwargs)


class TestReportingTrends(unittest.TestCase):
    def test_initial_receipt_date_not_latest_update(self):
        data = reports((1, "01-JAN-24"), (2, "18-FEB-24"))
        data["DATRECEIVED"] = ["01-JUL-26", "15-JUL-26"]
        result = summarize(data)
        self.assertEqual(result.monthly["month_start"].dt.strftime("%Y-%m").tolist(),
                         ["2024-01", "2024-02"])
        self.assertEqual(result.monthly["report_count"].tolist(), [1, 1])

    def test_monthly_order_zero_months_and_annual_totals(self):
        data = reports((1, "01-FEB-25"), (2, "25-NOV-24"), (3, "29-FEB-24"))
        result = summarize(data)
        self.assertEqual(result.monthly["month_start"].iloc[0], pd.Timestamp("2024-02-01"))
        self.assertEqual(result.monthly["month_start"].iloc[-1], pd.Timestamp("2025-02-01"))
        self.assertEqual(len(result.monthly), 13)
        self.assertEqual(result.monthly["report_count"].tolist(), [1]+[0]*8+[1, 0, 0, 1])
        self.assertEqual(result.annual.to_dict("records"),
                         [{"year": 2024, "report_count": 2}, {"year": 2025, "report_count": 1}])
        self.assertEqual(result.selected_reports, 3)

    def test_explicit_bounds_include_zero_months_and_exact_days(self):
        data = reports((1, "01-JAN-24"), (2, "15-JAN-24"),
                       (3, "01-MAR-24"), (4, "20-MAR-24"))
        result = summarize(data, start_date="2024-01-15", end_date="2024-03-01")
        self.assertEqual(result.monthly["report_count"].tolist(), [1, 0, 1])
        self.assertEqual(result.excluded_period_reports, 2)
        self.assertEqual(result.selected_reports, 2)

    def test_explicit_empty_period_returns_zero_months(self):
        result = summarize(reports(), start_date="2024-11-01", end_date="2025-01-31")
        self.assertEqual(result.monthly["report_count"].tolist(), [0, 0, 0])
        self.assertEqual(result.annual.to_dict("records"),
                         [{"year": 2024, "report_count": 0}, {"year": 2025, "report_count": 0}])

    def test_empty_input_preserves_schema(self):
        result = summarize(reports())
        self.assertEqual(result.monthly.columns.tolist(),
                         ["month_start", "year", "month", "report_count", "mom_percent"])
        self.assertTrue(result.monthly.empty)
        self.assertTrue(result.annual.empty)
        self.assertEqual(result.total_reports, 0)

    def test_duplicate_report_id_counted_only_once(self):
        data = reports(("001", "01-JAN-24"), (1, "2024-01-01"),
                       ("1.0", None), (2, "2024-01-01"))
        result = summarize(data)
        self.assertEqual(result.total_reports, 2)
        self.assertEqual(result.duplicate_id_rows, 2)
        self.assertEqual(result.monthly["report_count"].tolist(), [2])
        self.assertEqual(result.missing_date_rows, 1)

    def test_conflicting_dates_do_not_double_count_or_arbitrarily_select(self):
        data = reports((1, "01-JAN-24"), (1, "02-FEB-24"),
                       (2, "01-JAN-24"), (2, "02-JAN-24"),
                       (3, "15-JAN-24"))
        result = summarize(data)
        self.assertEqual(result.conflicting_date_reports, 2)
        self.assertEqual(result.selected_reports, 1)
        self.assertEqual(result.monthly["report_count"].tolist(), [1])

    def test_missing_and_invalid_dates_separately_diagnosed(self):
        data = reports((1, None), (2, " "), (3, "31-FEB-24"),
                       (4, "01/02/24"), (5, 20240101), (6, "01-JAN-24"))
        result = summarize(data)
        self.assertEqual(result.total_reports, 6)
        self.assertEqual(result.missing_date_rows, 2)
        self.assertEqual(result.invalid_date_rows, 3)
        self.assertEqual(result.undated_reports, 5)
        self.assertEqual(result.selected_reports, 1)

    def test_normalizes_ids_without_precision_loss(self):
        data = reports(("9007199254740992", "01-JAN-24"),
                       ("9007199254740993", "01-JAN-24"),
                       (None, "01-JAN-24"), (0, "01-JAN-24"),
                       (1.5, "01-JAN-24"), (True, "01-JAN-24"))
        result = summarize(data)
        self.assertEqual(result.invalid_id_rows, 4)
        self.assertEqual(result.total_reports, 2)
        self.assertEqual(result.monthly["report_count"].tolist(), [2])

    def test_parses_original_iso_and_cleaned_datetime(self):
        data = reports((1, " 01-jan-24 "), (2, "2024-01-02"),
                       (3, pd.Timestamp("2024-01-03 14:30:00")),
                       (4, "2024-01-04T12:00:00"), (5, "01-JAN-2024"))
        result = summarize(data)
        self.assertEqual(result.selected_reports, 5)
        self.assertEqual(result.monthly["report_count"].tolist(), [5])

    def test_mom_percent_undefined_for_zero_preceding_month(self):
        result = summarize(reports((1, "01-JAN-24"), (2, "01-FEB-24"),
                                   (3, "02-FEB-24"), (4, "01-APR-24")))
        changes = result.monthly["mom_percent"]
        self.assertTrue(pd.isna(changes.iloc[0]))
        self.assertEqual(changes.iloc[1], 100)
        self.assertEqual(changes.iloc[2], -100)
        self.assertTrue(pd.isna(changes.iloc[3]))

    def test_one_sided_filter(self):
        data = reports((1, "01-JAN-24"), (2, "01-MAR-24"))
        result = summarize(data, start_date="2024-02-01")
        self.assertEqual(result.monthly["report_count"].tolist(), [0, 1])
        result = summarize(data, end_date="2024-02-29")
        self.assertEqual(result.monthly["report_count"].tolist(), [1, 0])

    def test_invalid_bounds_rejected(self):
        with self.assertRaisesRegex(ValueError, "start_date"):
            summarize(reports(), start_date="not a date")
        with self.assertRaisesRegex(ValueError, "end_date"):
            summarize(reports(), end_date="2024-02-30")
        with self.assertRaisesRegex(ValueError, "start_date"):
            summarize(reports(), start_date="2025-01-01", end_date="2024-12-31")

    def test_missing_required_columns(self):
        data = reports((1, "01-JAN-24"))
        for col in data.columns:
            with self.subTest(column=col):
                with self.assertRaisesRegex(ValueError, col):
                    summarize(data.drop(columns=[col]))

    def test_filtered_nonmutation_and_reconciliation(self):
        original = reports((1, "01-JAN-24"), (2, "02-MAR-24"), (3, None),
                           (4, "01-FEB-24"), (4, "01-APR-24"), (5, "01-JUN-24"))
        subset = original.loc[original.REPORT_ID != 1]
        before = subset.copy(deep=True)
        result = summarize(subset, start_date="2024-03-01", end_date="2024-03-31")
        assert_frame_equal(subset, before)
        self.assertEqual(result.total_reports, result.undated_reports +
                         result.conflicting_date_reports + result.excluded_period_reports +
                         result.selected_reports)
        self.assertEqual(result.monthly["report_count"].sum(), result.selected_reports)
        self.assertEqual(result.annual["report_count"].sum(), result.selected_reports)


if __name__ == "__main__":
    unittest.main()
