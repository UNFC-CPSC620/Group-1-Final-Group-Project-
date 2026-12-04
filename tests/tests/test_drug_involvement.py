import pandas as pd
import pytest

from src.analytics import analyze_drug_involvement
from src.data_loader import load_datasets
from src.data_cleaning import clean_datasets

@pytest.fixture
def drug_data():
    return pd.DataFrame({
        "REPORT_ID": [1, 1, 2, 3, 3],
        "DRUGNAME": ["Drug A", "Drug B", "Drug C", "Drug A", "Drug D"],
        "DRUGINVOLV_ENG": [
            "Suspect", "Concomitant", "Suspect",
            "Suspect", "Concomitant"
        ]
    })


def test_identifies_suspect_drugs(drug_data):
    result = analyze_drug_involvement(drug_data)
    assert result["suspect_drugs"] == ["Drug A", "Drug C"]


def test_identifies_concomitant_drugs(drug_data):
    result = analyze_drug_involvement(drug_data)
    assert result["concomitant_drugs"] == ["Drug B", "Drug D"]


def test_counts_distinct_reports_by_drug_role(drug_data):
    result = analyze_drug_involvement(drug_data)
    assert result["suspect_reports"] == 3
    assert result["concomitant_reports"] == 2


def test_normalizes_report_ids():
    data = pd.DataFrame({
        "REPORT_ID": [1, "001", " 1 ", 0, -2, "bad", None],
        "DRUGNAME": ["A"] * 7,
        "DRUGINVOLV_ENG": ["Suspect"] * 7
    })

    result = analyze_drug_involvement(data)

    assert result["suspect_reports"] == 1


def test_preserves_large_report_ids():
    data = pd.DataFrame({
        "REPORT_ID": [
            "12345678901234567890",
            "012345678901234567890"
        ],
        "DRUGNAME": ["A", "B"],
        "DRUGINVOLV_ENG": ["Suspect", "Suspect"]
    })

    result = analyze_drug_involvement(data)

    assert result["suspect_reports"] == 1


def test_cleans_drug_names_and_handles_non_string_values():
    data = pd.DataFrame({
        "REPORT_ID": [1, 2, 3, 4, 5],
        "DRUGNAME": [" A ", "", "   ", None, 123],
        "DRUGINVOLV_ENG": ["Suspect"] * 5
    })

    result = analyze_drug_involvement(data)

    assert result["suspect_drugs"] == ["123", "A"]
    assert result["suspect_reports"] == 5


def test_ignores_unknown_and_missing_roles():
    data = pd.DataFrame({
        "REPORT_ID": [1, 2, 3, 4],
        "DRUGNAME": ["A", "B", "C", "D"],
        "DRUGINVOLV_ENG": ["Suspect", "Unknown", None, ""]
    })

    result = analyze_drug_involvement(data)

    assert result["suspect_drugs"] == ["A"]
    assert result["suspect_reports"] == 1
    assert result["concomitant_drugs"] == []
    assert result["concomitant_reports"] == 0


def test_handles_empty_dataframe():
    data = pd.DataFrame(columns=[
        "REPORT_ID", "DRUGNAME", "DRUGINVOLV_ENG"
    ])

    result = analyze_drug_involvement(data)

    assert result == {
        "suspect_drugs": [],
        "concomitant_drugs": [],
        "suspect_reports": 0,
        "concomitant_reports": 0
    }


def test_handles_duplicate_rows():
    data = pd.DataFrame({
        "REPORT_ID": [1, 1],
        "DRUGNAME": ["A", "A"],
        "DRUGINVOLV_ENG": ["Suspect", "Suspect"]
    })

    result = analyze_drug_involvement(data)

    assert result["suspect_drugs"] == ["A"]
    assert result["suspect_reports"] == 1


def test_rejects_invalid_input():
    with pytest.raises(TypeError):
        analyze_drug_involvement(None)


def test_rejects_missing_columns():
    data = pd.DataFrame({"REPORT_ID": [1]})

    with pytest.raises(ValueError):
        analyze_drug_involvement(data)


def test_does_not_modify_original_data(drug_data):
    original = drug_data.copy(deep=True)

    analyze_drug_involvement(drug_data)

    pd.testing.assert_frame_equal(drug_data, original)
