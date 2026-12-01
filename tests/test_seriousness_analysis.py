"""US04 acceptance tests: report-level seriousness and indicator summaries."""

import unittest

import pandas as pd
from pandas.testing import assert_frame_equal


# Import inside each test so a missing implementation yields genuine RED
# failures while still letting the test runner discover every specification.
def summarize(reports):
    from src.seriousness import summarize_seriousness

    return summarize_seriousness(reports)


INDICATORS = [
    "HOSP_REQUIRED",
    "LIFE_THREATENING",
    "DEATH",
    "DISABILITY",
    "CONGENITAL_ANOMALY",
    "OTHER_MEDICALLY_IMP_COND",
]


def reports(*rows):
    """Supply minimal realistic report records; unspecified fields are unknown."""
    columns = ["REPORT_ID", "SERIOUSNESS_CODE", "SERIOUSNESS_ENG", *INDICATORS]
    return pd.DataFrame(rows, columns=columns)


class TestSeriousnessAnalysis(unittest.TestCase):
    def test_classification_counts_and_explicit_denominator(self):
        data = reports(
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious"},
            {"REPORT_ID": 2, "SERIOUSNESS_CODE": 2, "SERIOUSNESS_ENG": "Not Serious"},
            {"REPORT_ID": 3, "SERIOUSNESS_CODE": None},
            {"REPORT_ID": 4, "SERIOUSNESS_ENG": " serious "},
        )
        result = summarize(data)
        self.assertEqual(result.total_reports, 4)
        self.assertEqual(list(result.classification["seriousness"]), ["Serious", "Not Serious", "Unknown"])
        self.assertEqual(list(result.classification["count"]), [2, 1, 1])
        self.assertEqual(list(result.classification["percent"]), [50, 25, 25])
        self.assertEqual(list(result.classification["denominator"]), [4, 4, 4])

    def test_all_six_indicators_and_overlap(self):
        data = reports(
            {"REPORT_ID": 1, "HOSP_REQUIRED": 1, "LIFE_THREATENING": "1", "DEATH": "1.0",
             "DISABILITY": 2, "CONGENITAL_ANOMALY": "2", "OTHER_MEDICALLY_IMP_COND": 1},
            {"REPORT_ID": 2, "HOSP_REQUIRED": "2.0", "LIFE_THREATENING": 1, "DEATH": 2,
             "DISABILITY": None, "CONGENITAL_ANOMALY": 1, "OTHER_MEDICALLY_IMP_COND": "2"},
            {"REPORT_ID": 3, "HOSP_REQUIRED": None, "LIFE_THREATENING": "invalid", "DEATH": 2,
             "DISABILITY": 1, "CONGENITAL_ANOMALY": None, "OTHER_MEDICALLY_IMP_COND": 1},
        )
        result = summarize(data)
        indicators = result.indicators.set_index("column")
        self.assertEqual(set(indicators.index), set(INDICATORS))
        expected = {
            "HOSP_REQUIRED": (1, 1, 1),
            "LIFE_THREATENING": (2, 0, 1),
            "DEATH": (1, 2, 0),
            "DISABILITY": (1, 1, 1),
            "CONGENITAL_ANOMALY": (1, 1, 1),
            "OTHER_MEDICALLY_IMP_COND": (2, 1, 0),
        }
        for column, counts in expected.items():
            with self.subTest(column=column):
                row = indicators.loc[column]
                self.assertEqual(tuple(row[["positive_count", "negative_count", "unknown_count"]]), counts)
                self.assertEqual(row["denominator"], 3)
                for status, count in zip(("positive", "negative", "unknown"), counts):
                    self.assertAlmostEqual(row[f"{status}_percent"], count / 3 * 100)
        self.assertGreater(indicators["positive_count"].sum(), result.total_reports)

    def test_report_ids_are_normalized_and_deduplicated(self):
        data = reports(
            {"REPORT_ID": "001", "SERIOUSNESS_CODE": "01", "HOSP_REQUIRED": 1},
            {"REPORT_ID": 1, "SERIOUSNESS_ENG": "Serious", "HOSP_REQUIRED": 1},
            {"REPORT_ID": "1.0", "SERIOUSNESS_CODE": None, "HOSP_REQUIRED": None},
            {"REPORT_ID": 2.0, "SERIOUSNESS_CODE": "02", "HOSP_REQUIRED": 2},
        )
        result = summarize(data)
        self.assertEqual(result.total_reports, 2)
        self.assertEqual(result.duplicate_id_rows, 2)
        self.assertEqual(result.invalid_id_rows, 0)
        self.assertEqual(list(result.classification["count"]), [1, 1, 0])
        self.assertEqual(result.indicators.set_index("column").loc["HOSP_REQUIRED", "positive_count"], 1)

    def test_conflicting_duplicate_values_and_code_label_disagreement_are_unknown(self):
        data = reports(
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": "01", "HOSP_REQUIRED": 1},
            {"REPORT_ID": 1, "SERIOUSNESS_ENG": "Not Serious", "HOSP_REQUIRED": 2},
            {"REPORT_ID": 2, "SERIOUSNESS_CODE": 1, "SERIOUSNESS_ENG": "Not Serious"},
            {"REPORT_ID": 2, "SERIOUSNESS_CODE": 1, "SERIOUSNESS_ENG": "Serious"},
            {"REPORT_ID": 3, "SERIOUSNESS_CODE": 2, "HOSP_REQUIRED": 2},
        )
        result = summarize(data)
        self.assertEqual(list(result.classification["count"]), [0, 1, 2])
        hospital = result.indicators.set_index("column").loc["HOSP_REQUIRED"]
        self.assertEqual(tuple(hospital[["positive_count", "negative_count", "unknown_count"]]), (0, 1, 2))

    def test_known_evidence_is_retained_when_other_duplicate_values_are_missing(self):
        data = reports(
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": None, "HOSP_REQUIRED": None},
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": "01", "HOSP_REQUIRED": 1},
            {"REPORT_ID": 2, "SERIOUSNESS_ENG": "Not Serious", "HOSP_REQUIRED": 2},
        )
        result = summarize(data)
        self.assertEqual(list(result.classification["count"]), [1, 1, 0])
        self.assertEqual(result.indicators.set_index("column").loc["HOSP_REQUIRED", "positive_count"], 1)

    def test_invalid_ids_are_excluded_and_counted(self):
        data = reports(*[
            {"REPORT_ID": value, "SERIOUSNESS_CODE": "01", "DEATH": 1}
            for value in (None, "", "   ", "xyz", 0, -7, 1.5, True, float("inf"), 4)
        ])
        result = summarize(data)
        self.assertEqual(result.invalid_id_rows, 9)
        self.assertEqual(result.total_reports, 1)
        self.assertEqual(list(result.classification["count"]), [1, 0, 0])
        self.assertEqual(result.indicators.set_index("column").loc["DEATH", "positive_count"], 1)

    def test_large_integer_ids_are_not_collapsed_by_floating_point_conversion(self):
        result = summarize(reports(
            {"REPORT_ID": "9007199254740992", "SERIOUSNESS_CODE": 1},
            {"REPORT_ID": "9007199254740993", "SERIOUSNESS_CODE": 2},
        ))
        self.assertEqual(result.total_reports, 2)
        self.assertEqual(list(result.classification["count"]), [1, 1, 0])

    def test_unknown_codes_and_missing_labels_are_not_assumed_negative(self):
        result = summarize(reports(
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": "99", "SERIOUSNESS_ENG": "Unknown", "DEATH": 0},
            {"REPORT_ID": 2, "SERIOUSNESS_CODE": "", "SERIOUSNESS_ENG": "  ", "DEATH": "unknown"},
        ))
        self.assertEqual(list(result.classification["count"]), [0, 0, 2])
        death = result.indicators.set_index("column").loc["DEATH"]
        self.assertEqual(tuple(death[["positive_count", "negative_count", "unknown_count"]]), (0, 0, 2))

    def test_known_label_fallback_and_cleaned_indicator_notation(self):
        result = summarize(reports(
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": "99", "SERIOUSNESS_ENG": "SERIOUS", "HOSP_REQUIRED": "Yes"},
            {"REPORT_ID": 2, "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": None, "HOSP_REQUIRED": False},
        ))
        self.assertEqual(list(result.classification["count"]), [1, 1, 0])
        hospital = result.indicators.set_index("column").loc["HOSP_REQUIRED"]
        self.assertEqual(tuple(hospital[["positive_count", "negative_count", "unknown_count"]]), (1, 1, 0))

    def test_empty_and_all_invalid_input_has_zero_denominators(self):
        for frame in (reports(), reports({"REPORT_ID": None})):
            with self.subTest(rows=len(frame)):
                result = summarize(frame)
                self.assertEqual(result.total_reports, 0)
                self.assertEqual(result.invalid_id_rows, len(frame))
                self.assertEqual(list(result.classification["count"]), [0, 0, 0])
                self.assertTrue((result.classification["percent"] == 0).all())
                self.assertTrue((result.classification["denominator"] == 0).all())
                for status in ("positive", "negative", "unknown"):
                    self.assertTrue((result.indicators[f"{status}_count"] == 0).all())
                    self.assertTrue((result.indicators[f"{status}_percent"] == 0).all())
                self.assertTrue((result.indicators["denominator"] == 0).all())

    def test_missing_required_columns_are_reported(self):
        with self.assertRaisesRegex(ValueError, "REPORT_ID"):
            summarize(reports().drop(columns=["REPORT_ID"]))
        with self.assertRaisesRegex(ValueError, "DEATH"):
            summarize(reports().drop(columns=["DEATH"]))
        with self.assertRaisesRegex(ValueError, "SERIOUSNESS_CODE"):
            summarize(reports().drop(columns=["SERIOUSNESS_CODE", "SERIOUSNESS_ENG"]))

    def test_input_is_not_mutated_and_can_be_filtered(self):
        original = reports(
            {"REPORT_ID": 1, "SERIOUSNESS_CODE": "01", "HOSP_REQUIRED": 1},
            {"REPORT_ID": 2, "SERIOUSNESS_CODE": "02", "HOSP_REQUIRED": 2},
        )
        subset = original.loc[original["REPORT_ID"] == 1]
        before = subset.copy(deep=True)
        result = summarize(subset)
        assert_frame_equal(subset, before)
        self.assertEqual(result.total_reports, 1)
        self.assertEqual(result.classification["count"].sum(), 1)
        self.assertEqual(list(result.classification["percent"]), [100, 0, 0])


if __name__ == "__main__":
    unittest.main()
