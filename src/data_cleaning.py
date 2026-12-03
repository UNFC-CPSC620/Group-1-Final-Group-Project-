
import pandas as pd
import pytest

from src.data_cleaning import clean_dataframe


def test_clean_dataframe_removes_duplicates():
    df = pd.DataFrame({
        "REPORT_ID": [1, 1, 2],
        "Name": ["Ana", "Ana", "Luis"]
    })

    cleaned = clean_dataframe(df)

    assert len(cleaned) == 2


def test_clean_dataframe_standardizes_column_names():
    df = pd.DataFrame({
        " Patient Name ": ["Ana"],
        " Report ID ": [1]
    })

    cleaned = clean_dataframe(df)

    assert list(cleaned.columns) == ["Patient_Name", "Report_ID"]


def test_clean_dataframe_removes_extra_spaces():
    df = pd.DataFrame({
        "Name": [" Ana ", " Luis "]
    })

    cleaned = clean_dataframe(df)

    assert cleaned["Name"].tolist() == ["Ana", "Luis"]


def test_clean_dataframe_converts_empty_strings_to_missing():
    df = pd.DataFrame({
        "Name": ["Ana", "", "   "]
    })

    cleaned = clean_dataframe(df)

    assert pd.isna(cleaned["Name"].iloc[1])
    assert pd.isna(cleaned["Name"].iloc[2])


def test_clean_dataframe_does_not_modify_original():
    df = pd.DataFrame({
        "Name": [" Ana ", "Luis"]
    })

    original = df.copy(deep=True)

    clean_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_clean_dataframe_resets_index():
    df = pd.DataFrame({
        "Name": ["Ana", "Luis"]
    }, index=[5, 9])

    cleaned = clean_dataframe(df)

    assert list(cleaned.index) == [0, 1]


def test_clean_dataframe_rejects_invalid_input():
    with pytest.raises(TypeError):
        clean_dataframe(None)
