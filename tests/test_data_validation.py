import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from src import data_validation


@pytest.fixture
def datasets():
    reports = pd.DataFrame({"REPORT_ID": [1, 2, 3]})
    drugs = pd.DataFrame({"REPORT_DRUG_ID": [10, 11], "REPORT_ID": [1, 2]})
    reactions = pd.DataFrame({"REACTION_ID": [20, 21], "REPORT_ID": [1, 2]})
    return reports, drugs, reactions


def test_accepts_valid_primary_and_foreign_keys(datasets):
    summary = data_validation.validate_datasets(*datasets)

    assert summary["issues"] == []


@pytest.mark.parametrize(
    ("index", "table", "column"),
    [
        (0, "reports", "REPORT_ID"),
        (1, "report_drugs", "REPORT_DRUG_ID"),
        (1, "report_drugs", "REPORT_ID"),
        (2, "reactions", "REACTION_ID"),
        (2, "reactions", "REPORT_ID"),
    ],
)
def test_describes_missing_required_column(datasets, index, table, column):
    frames = list(datasets)
    frames[index] = frames[index].drop(columns=column)

    with pytest.raises(ValueError) as error:
        data_validation.validate_datasets(*frames)

    message = str(error.value)
    assert table in message
    assert column in message


def test_describes_all_missing_required_columns_in_one_dataset(datasets):
    reports, report_drugs, reactions = datasets
    report_drugs = report_drugs.drop(columns=["REPORT_DRUG_ID", "REPORT_ID"])

    with pytest.raises(ValueError) as error:
        data_validation.validate_datasets(reports, report_drugs, reactions)

    message = str(error.value)
    assert "report_drugs" in message
    assert "REPORT_DRUG_ID" in message
    assert "REPORT_ID" in message


@pytest.mark.parametrize(
    ("index", "table", "column"),
    [
        (0, "reports", "REPORT_ID"),
        (1, "report_drugs", "REPORT_DRUG_ID"),
        (2, "reactions", "REACTION_ID"),
    ],
)
def test_reports_missing_primary_keys(datasets, index, table, column):
    datasets[index][column] = pd.Series([pd.NA, *datasets[index][column].iloc[1:]], dtype="Int64")

    summary = data_validation.validate_datasets(*datasets)

    assert {
        "table": table,
        "column": column,
        "kind": "missing_primary_key",
        "count": 1,
    } in summary["issues"]


@pytest.mark.parametrize(
    ("index", "table", "column"),
    [
        (0, "reports", "REPORT_ID"),
        (1, "report_drugs", "REPORT_DRUG_ID"),
        (2, "reactions", "REACTION_ID"),
    ],
)
def test_reports_duplicate_primary_keys(datasets, index, table, column):
    frame = datasets[index]
    frame.loc[1, column] = frame.loc[0, column]

    summary = data_validation.validate_datasets(*datasets)

    assert {
        "table": table,
        "column": column,
        "kind": "duplicate_primary_key",
        "count": 2,
    } in summary["issues"]


@pytest.mark.parametrize(("index", "table"), [(1, "report_drugs"), (2, "reactions")])
def test_reports_foreign_keys_without_matching_reports(datasets, index, table):
    datasets[index].loc[0, "REPORT_ID"] = 999

    summary = data_validation.validate_datasets(*datasets)

    assert summary["issues"] == [
        {"table": table, "column": "REPORT_ID", "kind": "orphan_foreign_key", "count": 1}
    ]


@pytest.mark.parametrize(("index", "table"), [(1, "report_drugs"), (2, "reactions")])
def test_reports_missing_foreign_keys_separately(datasets, index, table):
    datasets[index]["REPORT_ID"] = pd.Series([pd.NA, 2], dtype="Int64")

    summary = data_validation.validate_datasets(*datasets)

    assert summary["issues"] == [
        {"table": table, "column": "REPORT_ID", "kind": "missing_foreign_key", "count": 1}
    ]


def test_accepts_one_report_with_many_drugs_and_reactions(datasets):
    reports, drugs, reactions = datasets
    drugs.loc[2] = [12, 1]
    reactions.loc[2] = [22, 1]

    summary = data_validation.validate_datasets(reports, drugs, reactions)

    assert summary["issues"] == []


def test_counts_distinct_reports_with_both_drugs_and_reactions(datasets):
    reports, drugs, reactions = datasets
    drugs.loc[2] = [12, 1]
    reactions.loc[1, "REPORT_ID"] = 3
    reactions.loc[2] = [22, 1]

    summary = data_validation.validate_datasets(reports, drugs, reactions)

    assert summary["reports_with_drugs_and_reactions"] == 1


def test_summarizes_multiple_problems_without_changing_input_records(datasets):
    reports, drugs, reactions = datasets
    drugs.loc[1, "REPORT_DRUG_ID"] = drugs.loc[0, "REPORT_DRUG_ID"]
    reactions.loc[0, "REPORT_ID"] = 999
    originals = [frame.copy(deep=True) for frame in (reports, drugs, reactions)]

    summary = data_validation.validate_datasets(reports, drugs, reactions)

    assert sorted(summary["issues"], key=lambda issue: issue["table"]) == [
        {
            "table": "reactions",
            "column": "REPORT_ID",
            "kind": "orphan_foreign_key",
            "count": 1,
        },
        {
            "table": "report_drugs",
            "column": "REPORT_DRUG_ID",
            "kind": "duplicate_primary_key",
            "count": 2,
        },
    ]
    for actual, original in zip((reports, drugs, reactions), originals):
        assert_frame_equal(actual, original)
