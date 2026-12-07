"""Focused regressions for #49 shared report ID contract."""
import unittest

import pandas as pd
from src.report_ids import normalize_report_ids


class TestReportIDs(unittest.TestCase):
    def check_values(self, source, expected, index=None):
        original = pd.Series(source, dtype="object", index=index)
        snapshot = original.copy(deep=True)
        actual = normalize_report_ids(original)
        pd.testing.assert_series_equal(actual, pd.Series(expected, dtype="string", index=original.index))
        pd.testing.assert_series_equal(original, snapshot)

    def test_equivalent_forms(self):
        self.check_values([1, "001", "  +0001 ", "1.0", "+01.000", 2.0], ["1", "1", "1", "1", "1", "2"])

    def test_large_exact_identifiers(self):
        self.check_values([9007199254740993, "09007199254740993.0", 9007199254740995],
                          ["9007199254740993", "9007199254740993", "9007199254740995"])

    def test_invalid_identifiers(self):
        self.check_values([None, pd.NA, float("nan"), True, False, 0, "000.0", -2, "1.5", 1.25, "bad", "1e3", "", "+", "1 2"],
                          [pd.NA]*15)

    def test_preserves_index_with_duplicates(self):
        self.check_values(["01", None, 3], ["1", pd.NA, "3"], index=pd.Index([9,9,2], name="row"))

    def test_empty(self):
        self.check_values([], [])
