"""US08 acceptance tests for report-level PT and SOC rankings."""
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal


def reactions(*rows):
    return pd.DataFrame(rows, columns=["REPORT_ID", "PT_NAME_ENG", "SOC_NAME_ENG"])


def summarize(data, **kwargs):
    from src.reaction_analysis import summarize_reactions

    return summarize_reactions(data, **kwargs)


class TestReactionAnalysis(unittest.TestCase):
    def setUp(self):
        self.data = reactions(
            ("1", "Headache", "Nervous system"),
            ("1", "Headache", "Nervous system"),
            ("1", "Nausea", "Gastrointestinal"),
            ("2", "Headache", "Nervous system"),
            ("3", "Fatigue", "General"),
            ("3", "Weakness", "General"),
            ("4", None, None),
        )

    def test_preferred_terms_count_distinct_reports(self):
        result = summarize(self.data)
        pt = result.preferred_terms.set_index("preferred_term")
        self.assertEqual(pt["report_count"].to_dict(),
                         {"Headache": 2, "Fatigue": 1, "Nausea": 1, "Weakness": 1})
        self.assertEqual(result.total_reports, 4)
        self.assertEqual(result.included_reaction_rows, 7)

    def test_system_organ_class_deduplicates_multiple_terms(self):
        result = summarize(self.data)
        soc = result.system_organ_classes.set_index("system_organ_class")
        self.assertEqual(soc["report_count"].to_dict(),
                         {"Nervous system": 2, "Gastrointestinal": 1, "General": 1})

    def test_explicit_denominators_and_overlapping_reports(self):
        result = summarize(self.data)
        for table in (result.preferred_terms, result.system_organ_classes):
            self.assertTrue(table["denominator"].eq(4).all())
            self.assertTrue(table["percent"].eq(table["report_count"] / 4 * 100).all())
        self.assertGreater(result.preferred_terms["percent"].sum(), 100)

    def test_ranking_ties_deterministically(self):
        result = summarize(self.data.sample(frac=1, random_state=21))
        self.assertEqual(result.preferred_terms["preferred_term"].tolist(),
                         ["Headache", "Fatigue", "Nausea", "Weakness"])
        self.assertEqual(result.preferred_terms["rank"].tolist(), [1, 2, 3, 4])
        self.assertEqual(result.system_organ_classes["system_organ_class"].tolist(),
                         ["Nervous system", "Gastrointestinal", "General"])

    def test_top_n_applies_to_both_rankings_not_denominator(self):
        result = summarize(self.data, top_n=2)
        self.assertEqual(result.preferred_terms["preferred_term"].tolist(),
                         ["Headache", "Fatigue"])
        self.assertEqual(result.system_organ_classes["system_organ_class"].tolist(),
                         ["Nervous system", "Gastrointestinal"])
        self.assertTrue(result.preferred_terms["denominator"].eq(4).all())
        self.assertEqual(result.unique_preferred_terms, 4)
        self.assertEqual(result.unique_system_organ_classes, 3)

    def test_top_n_validation(self):
        for value in (0, -1, 2.5, True, "2"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "top_n"):
                    summarize(self.data, top_n=value)

    def test_missing_blank_labels_handle_independently(self):
        data = reactions(("1", None, "General"), ("2", "   ", "General"),
                         ("3", "Fatigue", None), ("4", "Fatigue", "  "),
                         ("5", "  Fatigue ", " General "))
        result = summarize(data)
        self.assertEqual(result.missing_pt_rows, 2)
        self.assertEqual(result.missing_soc_rows, 2)
        self.assertEqual(result.preferred_terms["report_count"].tolist(), [3])
        self.assertEqual(result.system_organ_classes["report_count"].tolist(), [3])
        self.assertEqual(result.total_reports, 5)

    def test_normalize_ids_without_numeric_precision_loss(self):
        data = reactions(("001", "A", "X"), (1, "A", "X"),
                         ("1.0", "A", "X"), ("9007199254740992", "A", "X"),
                         ("9007199254740993", "A", "X"))
        result = summarize(data)
        self.assertEqual(result.total_reports, 3)
        self.assertEqual(result.preferred_terms["report_count"].tolist(), [3])

    def test_exclude_and_count_invalid_ids(self):
        invalid = (None, "", "x", "0", -1, 1.5, True, float("inf"))
        data = reactions(*[(x, "A", "X") for x in invalid], ("2", "B", "Y"))
        result = summarize(data)
        self.assertEqual(result.invalid_id_rows, len(invalid))
        self.assertEqual(result.total_reports, 1)
        self.assertEqual(result.preferred_terms["preferred_term"].tolist(), ["B"])

    def test_optional_cohort_includes_reports_without_reactions(self):
        result = summarize(self.data, report_ids=pd.Series(["001", 1, "2", "5", None, "x"]))
        self.assertEqual(result.total_reports, 3)
        self.assertEqual(result.reports_with_reactions, 2)
        self.assertEqual(result.excluded_cohort_rows, 3)
        self.assertEqual(result.included_reaction_rows, 4)
        self.assertEqual(result.preferred_terms["report_count"].tolist(), [2, 1])
        self.assertAlmostEqual(result.preferred_terms.iloc[0]["percent"], 200 / 3)

    def test_empty_cohort_and_empty_input_preserve_schema(self):
        for frame, cohort in ((self.data, []), (reactions(), None), (reactions(), [1])):
            with self.subTest(cohort=cohort, rows=len(frame)):
                result = summarize(frame, report_ids=cohort)
                self.assertEqual(result.total_reports, 1 if cohort == [1] else 0)
                self.assertEqual(result.reports_with_reactions, 0)
                self.assertEqual(result.preferred_terms.columns.tolist(),
                                 ["rank", "preferred_term", "report_count", "percent", "denominator"])
                self.assertEqual(result.system_organ_classes.columns.tolist(),
                                 ["rank", "system_organ_class", "report_count", "percent", "denominator"])
                self.assertTrue(result.preferred_terms.empty)
                self.assertTrue(result.system_organ_classes.empty)

    def test_valid_reports_with_no_known_labels(self):
        result = summarize(reactions(("1", None, None), ("2", "", "")))
        self.assertEqual(result.total_reports, 2)
        self.assertEqual(result.reports_with_reactions, 2)
        self.assertTrue(result.preferred_terms.empty)
        self.assertTrue(result.system_organ_classes.empty)

    def test_missing_required_columns_are_reported(self):
        for column in self.data.columns:
            with self.subTest(column=column):
                with self.assertRaisesRegex(ValueError, column):
                    summarize(self.data.drop(columns=[column]))

    def test_input_not_mutated_and_pre_filtered_data_supported(self):
        subset = self.data.loc[self.data.REPORT_ID.isin(["1", "2"])]
        before = subset.copy(deep=True)
        result = summarize(subset)
        assert_frame_equal(subset, before)
        self.assertEqual(result.total_reports, 2)
        self.assertEqual(result.preferred_terms["report_count"].tolist(), [2, 1])


if __name__ == "__main__":
    unittest.main()
