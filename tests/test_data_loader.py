import csv

import pandas as pd
import pytest

from src import data_loader


@pytest.fixture
def csv_dir(tmp_path):
    datasets = {
        "reports.csv": [
            ("REPORT_ID", "REPORT_NO"),
            (1, "00042"),
            (2, "00107"),
        ],
        "report_drugs.csv": [
            ("REPORT_DRUG_ID", "REPORT_ID"),
            (10, 1),
        ],
        "reactions.csv": [
            ("REACTION_ID", "REPORT_ID"),
            (20, 2),
        ],
    }
    for filename, rows in datasets.items():
        with (tmp_path / filename).open("w", encoding="utf-8", newline="") as csv_file:
            csv.writer(csv_file).writerows(rows)
    return tmp_path


def test_loads_three_separate_dataframes(csv_dir):
    datasets = data_loader.load_datasets(csv_dir)

    assert set(datasets) == {"reports", "report_drugs", "reactions"}
    assert all(isinstance(frame, pd.DataFrame) for frame in datasets.values())
    assert datasets["reports"]["REPORT_ID"].tolist() == [1, 2]
    assert datasets["report_drugs"]["REPORT_DRUG_ID"].tolist() == [10]
    assert datasets["reactions"]["REACTION_ID"].tolist() == [20]


@pytest.mark.parametrize(
    ("filename", "missing_column", "remaining_column"),
    [
        ("reports.csv", "REPORT_ID", "REPORT_NO"),
        ("reports.csv", "REPORT_NO", "REPORT_ID"),
        ("report_drugs.csv", "REPORT_DRUG_ID", "REPORT_ID"),
        ("report_drugs.csv", "REPORT_ID", "REPORT_DRUG_ID"),
        ("reactions.csv", "REACTION_ID", "REPORT_ID"),
        ("reactions.csv", "REPORT_ID", "REACTION_ID"),
    ],
)
def test_rejects_missing_required_column(csv_dir, filename, missing_column, remaining_column):
    (csv_dir / filename).write_text(f"{remaining_column}\n1\n", encoding="utf-8")

    with pytest.raises(ValueError) as error:
        data_loader.load_datasets(csv_dir)

    message = str(error.value)
    assert filename in message
    assert missing_column in message


@pytest.mark.parametrize("filename", ["reports.csv", "report_drugs.csv", "reactions.csv"])
def test_names_missing_csv_in_error(csv_dir, filename):
    (csv_dir / filename).unlink()

    with pytest.raises(FileNotFoundError, match=filename.replace(".", r"\.")):
        data_loader.load_datasets(csv_dir)


def test_preserves_leading_zeros_in_report_number(csv_dir):
    reports = data_loader.load_datasets(csv_dir)["reports"]

    assert reports["REPORT_NO"].tolist() == ["00042", "00107"]
