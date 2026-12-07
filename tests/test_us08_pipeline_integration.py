"""US08 pipeline acceptance: real loader/cleaner, not a mocked transformation."""
from pathlib import Path
import os

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src import data_loader, data_cleaning
from src.reaction_analysis import summarize_reactions


def _pipeline(data_dir):
    for module, symbol in ((data_loader, "load_datasets"),
                           (data_cleaning, "clean_datasets")):
        if not callable(getattr(module, symbol, None)):
            reason = f"{module.__name__}.{symbol} is not integrated yet"
            if os.environ.get("US08_REQUIRE_PIPELINE") == "1":
                pytest.fail(reason)
            pytest.skip(reason)
    raw = data_loader.load_datasets(data_dir)
    tables = tuple(raw[name] for name in ("reports", "report_drugs", "reactions"))
    return tables, data_cleaning.clean_datasets(*tables)


def test_loader_cleaner_reaction_rankings(tmp_path):
    large_a, large_b = "9007199254740992", "9007199254740993"
    ids = ["1", "2", "3", "4", large_a, large_b]
    pd.DataFrame({"REPORT_ID": ids, "REPORT_NO": ["001", "002", "003", "004", "005", "006"],
                  "GENDER_ENG": ["Female", "Female", "Male", "Female", "Female", "Female"]}).to_csv(
        tmp_path / "reports.csv", index=False
    )
    pd.DataFrame({"REPORT_DRUG_ID": range(1, 7), "REPORT_ID": ids}).to_csv(
        tmp_path / "report_drugs.csv", index=False
    )
    pd.DataFrame([
        (1, "1", " Headache ", "Nervous system"),
        (2, "1", "Headache", "Nervous system"),
        (3, "2", "Headache", "Nervous system"),
        (4, "2", "Nausea", "Gastrointestinal"),
        (5, "3", "Fatigue", "General"),
        (6, large_a, "Large ID", "General"),
        (7, large_b, "Large ID", "General"),
        (8, None, "Invalid ID", "General"),
    ], columns=["REACTION_ID", "REPORT_ID", "PT_NAME_ENG", "SOC_NAME_ENG"]).to_csv(
        tmp_path / "reactions.csv", index=False
    )
    raw, (reports, drugs, reactions) = _pipeline(tmp_path)
    assert reports["REPORT_NO"].iloc[0] == "001"
    assert str(reactions["REPORT_ID"].dtype) == "string"
    assert reactions["REPORT_ID"].iloc[5:7].tolist() == [large_a, large_b]
    assert pd.isna(reactions["REPORT_ID"].iloc[7])
    # Check that the cleaner did not modify its inputs.
    reloaded = data_loader.load_datasets(tmp_path)
    for frame, key in zip(raw, ("reports", "report_drugs", "reactions")):
        assert_frame_equal(frame, reloaded[key])
    before = reactions.copy(deep=True)
    full = summarize_reactions(reactions, report_ids=reports["REPORT_ID"])
    assert full.total_reports == 6
    assert full.reports_with_reactions == 5
    assert full.invalid_id_rows == 1
    assert full.preferred_terms.set_index("preferred_term")["report_count"].to_dict() == {
        "Headache": 2, "Large ID": 2, "Fatigue": 1, "Nausea": 1
    }
    # A dashboard must pass filtered report IDs, including reports without reactions.
    cohort = reports.loc[reports["GENDER_ENG"].eq("Female"), "REPORT_ID"]
    top = summarize_reactions(reactions, report_ids=cohort, top_n=2)
    assert top.total_reports == 5 and top.reports_with_reactions == 4
    assert top.preferred_terms["preferred_term"].tolist() == ["Headache", "Large ID"]
    assert top.preferred_terms["report_count"].tolist() == [2, 2]
    assert top.system_organ_classes["report_count"].tolist() == [2, 2]
    for table in (top.preferred_terms, top.system_organ_classes):
        assert table["denominator"].eq(5).all()
        assert table["percent"].eq(table["report_count"] / 5 * 100).all()
    empty = summarize_reactions(reactions, report_ids=[], top_n=2)
    assert empty.total_reports == 0 and empty.preferred_terms.empty
    assert empty.system_organ_classes.empty
    assert_frame_equal(reactions, before)


def test_original_cleaned_reaction_baseline():
    explicit = os.environ.get("VIGILANCE_DATA_DIR")
    data_dir = Path(explicit or "data")
    files = [data_dir / f"{name}.csv" for name in ("reports", "report_drugs", "reactions")]
    if not all(path.is_file() for path in files):
        if explicit:
            pytest.fail(f"Original CSVs missing from {data_dir}")
        pytest.skip("Original CSVs are deliberately not committed; set VIGILANCE_DATA_DIR")
    raw, (reports, drugs, reactions) = _pipeline(data_dir)
    assert [x.shape for x in (reports, drugs, reactions)] == [
        (151004, 25), (856399, 15), (631915, 5)]
    assert all(list(a.columns) == list(b.columns)
               for a, b in zip(raw, (reports, drugs, reactions)))
    result = summarize_reactions(reactions, report_ids=reports["REPORT_ID"])
    assert result.total_reports == result.reports_with_reactions == 151004
    assert result.input_rows == result.included_reaction_rows == 631915
    assert result.invalid_id_rows == result.excluded_cohort_rows == 0
    assert result.missing_pt_rows == result.missing_soc_rows == 17
    assert result.unique_preferred_terms == 9194
    assert result.unique_system_organ_classes == 27
    for col, name, table in [
        ("PT_NAME_ENG", "preferred_term", result.preferred_terms),
        ("SOC_NAME_ENG", "system_organ_class", result.system_organ_classes),
    ]:
        expected = (reactions.dropna(subset=[col])
                    .drop_duplicates(["REPORT_ID", col]).groupby(col).size())
        assert table.set_index(name)["report_count"].to_dict() == expected.to_dict()
        assert table["denominator"].eq(151004).all()
    assert result.preferred_terms.iloc[0]["preferred_term"] == "Drug ineffective"
    assert result.preferred_terms.iloc[0]["report_count"] == 23583
    assert result.system_organ_classes.iloc[0]["report_count"] == 78407
    baseline = summarize_reactions(raw[2], report_ids=raw[0]["REPORT_ID"])
    assert_frame_equal(result.preferred_terms, baseline.preferred_terms)
    assert_frame_equal(result.system_organ_classes, baseline.system_organ_classes)
    female = reports.loc[reports["GENDER_ENG"].astype("string").str.strip()
                         .str.casefold().eq("female"), "REPORT_ID"]
    filtered = summarize_reactions(reactions, report_ids=female, top_n=5)
    assert filtered.total_reports == female.nunique() == 85631
    for table in (filtered.preferred_terms, filtered.system_organ_classes):
        assert len(table) == 5
        assert table["denominator"].eq(85631).all()
        assert table["percent"].eq(table["report_count"] / 85631 * 100).all()
    assert filtered.preferred_terms.iloc[0]["report_count"] == 13988
    assert filtered.system_organ_classes.iloc[0]["report_count"] == 45100
