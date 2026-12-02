
import pandas as pd
import pytest

from src.analytics import analyze_drug_involvement


@pytest.fixture
def drug_data():
    return pd.DataFrame({
        "REPORT_ID": [1, 1, 2, 3, 3],
        "DRUGNAME": ["Drug A", "Drug B", "Drug C", "Drug A", "Drug D"],
        "DRUGINVOLV_ENG": [
            "Suspect",
            "Concomitant",
            "Suspect",
            "Suspect",
            "Concomitant"
        ]
    })


def test_identifies_suspect_drugs(drug_data):
    result = analyze_drug_involvement(drug_data)

    assert set(result["suspect_drugs"]) == {"Drug A", "Drug C"}


def test_identifies_concomitant_drugs(drug_data):
    result = analyze_drug_involvement(drug_data)

    assert set(result["concomitant_drugs"]) == {"Drug B", "Drug D"}


def test_counts_distinct_reports_by_drug_role(drug_data):
    result = analyze_drug_involvement(drug_data)

    assert result["suspect_reports"] == 3
    assert result["concomitant_reports"] == 2


def test_rejects_invalid_input():
    with pytest.raises((TypeError, ValueError)):
        analyze_drug_involvement(None)


def test_rejects_missing_columns():
    invalid_data = pd.DataFrame({"REPORT_ID": [1]})

    with pytest.raises(ValueError):
        analyze_drug_involvement(invalid_data)


def test_does_not_modify_original_data(drug_data):
    original = drug_data.copy(deep=True)

    analyze_drug_involvement(drug_data)

    pd.testing.assert_frame_equal(drug_data, original)
