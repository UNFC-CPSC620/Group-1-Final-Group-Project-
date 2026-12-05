
import pandas as pd
import pytest

from src.data_cleaning import clean_dataframe, clean_datasets


def test_clean_dataframe_standardizes_column_names():
    df = pd.DataFrame({
        " Patient Name ": ["Ana"],
        " Report ID ": ["001"]
    })

    cleaned = clean_dataframe(df)

    assert list(cleaned.columns) == [
        "Patient_Name",
        "Report_ID"
    ]


def test_clean_dataframe_removes_extra_spaces():
    df = pd.DataFrame({
        "Name": [" Ana ", " Pedro "]
    })

    cleaned = clean_dataframe(df)

    assert cleaned["Name"].tolist() == ["Ana", "Pedro"]


def test_clean_dataframe_converts_empty_strings_to_missing():
    df = pd.DataFrame({
        "Name": ["Ana", "", "   "],
        "ID": [1, 2, 3]
    })

    cleaned = clean_dataframe(df)

    assert cleaned["Name"].iloc[0] == "Ana"
    assert pd.isna(cleaned["Name"].iloc[1])
    assert pd.isna(cleaned["Name"].iloc[2])


def test_clean_dataframe_removes_duplicates():
    df = pd.DataFrame({
        "REPORT_ID": ["001", "001", "002"]
    })

    cleaned = clean_dataframe(df)

    assert len(cleaned) == 2


def test_clean_dataframe_preserves_report_id_as_string():
    df = pd.DataFrame({
        "REPORT_ID": ["001", "002", None]
    })

    cleaned = clean_dataframe(df)

    assert str(cleaned["REPORT_ID"].dtype) == "string"
    assert cleaned["REPORT_ID"].iloc[0] == "001"
    assert pd.isna(cleaned["REPORT_ID"].iloc[2])


def test_clean_dataframe_does_not_modify_original():
    df = pd.DataFrame({
        "Name": [" Ana ", "Ana"]
    })

    original = df.copy(deep=True)

    clean_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_clean_dataframe_resets_index():
    df = pd.DataFrame(
        {"Name": ["Ana", "Pedro"]},
        index=[5, 10]
    )

    cleaned = clean_dataframe(df)

    assert cleaned.index.tolist() == [0, 1]


def test_clean_dataframe_rejects_invalid_input():
    with pytest.raises(TypeError):
        clean_dataframe(None)


def test_clean_dataframe_rejects_duplicate_column_names():
    df = pd.DataFrame(
        [["001", "002"]],
        columns=["REPORT_ID", "REPORT_ID"]
    )

    with pytest.raises(ValueError):
        clean_dataframe(df)


def test_clean_datasets_returns_three_cleaned_dataframes():
    reports = pd.DataFrame({
        "REPORT_ID": ["001"]
    })

    drugs = pd.DataFrame({
        "REPORT_ID": ["001"]
    })

    reactions = pd.DataFrame({
        "REPORT_ID": ["001"]
    })

    result = clean_datasets(
        reports,
        drugs,
        reactions
    )

    assert len(result) == 3

    assert all(
        isinstance(df, pd.DataFrame)
        for df in result
    )

    assert all(
        df["REPORT_ID"].iloc[0] == "001"
        for df in result
    )
