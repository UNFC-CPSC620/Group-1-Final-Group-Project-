
import pandas as pd
import pytest

import src.data_cleaning as data_cleaning


def test_clean_dataframe_removes_duplicate_rows():
    df = pd.DataFrame({
        "Name": ["Ana", "Ana", "Luis"],
        "Age": [25, 25, 30]
    })

    result = data_cleaning.clean_dataframe(df)

    assert len(result) == 2


def test_clean_dataframe_standardizes_column_names():
    df = pd.DataFrame({
        " Patient Name ": ["Ana"],
        "Report ID": [123]
    })

    result = data_cleaning.clean_dataframe(df)

    assert list(result.columns) == ["patient_name", "report_id"]


def test_clean_dataframe_removes_extra_spaces():
    df = pd.DataFrame({"Name": [" Ana ", " Luis "]})

    result = data_cleaning.clean_dataframe(df)

    assert result["name"].tolist() == ["Ana", "Luis"]


def test_clean_dataframe_converts_empty_strings_to_missing():
    df = pd.DataFrame({"Name": ["Ana", "", "Luis"]})

    result = data_cleaning.clean_dataframe(df)

    assert pd.isna(result.loc[1, "name"])


def test_clean_dataframe_does_not_modify_original():
    df = pd.DataFrame({"Name": [" Ana ", "Ana"]})
    original = df.copy(deep=True)

    data_cleaning.clean_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_clean_dataframe_resets_index():
    df = pd.DataFrame({"Name": ["Ana", "Luis"]}, index=[5, 9])

    result = data_cleaning.clean_dataframe(df)

    assert result.index.tolist() == [0, 1]


def test_clean_dataframe_rejects_invalid_input():
    with pytest.raises(TypeError):
        data_cleaning.clean_dataframe(["Ana", "Luis"])
