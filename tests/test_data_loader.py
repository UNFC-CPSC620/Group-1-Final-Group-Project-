import csv

import pandas as pd
import pytest

from src import data_loader
from src.seriousness import summarize_seriousness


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


@pytest.fixture
def large_report_ids_csv_dir(csv_dir):
    report_ids = ("9007199254740992", "9007199254740993", "")
    with (csv_dir / "reports.csv").open("w", encoding="utf-8", newline="") as csv_file:
        writer = csv.writer(csv_file)
        writer.writerow([
            "REPORT_ID", "REPORT_NO", "SERIOUSNESS_CODE", "SERIOUSNESS_ENG",
            "HOSP_REQUIRED", "LIFE_THREATENING", "DEATH", "DISABILITY",
            "CONGENITAL_ANOMALY", "OTHER_MEDICALLY_IMP_COND",
        ])
        writer.writerows([
            (report_ids[0], "00042", "01", "Serious", 1, 2, 2, 2, 2, 2),
            (report_ids[1], "00107", "02", "Not Serious", 2, 2, 2, 2, 2, 2),
            (report_ids[2], "00008", "01", "Serious", 1, 2, 2, 2, 2, 2),
        ])

    for name, primary_key in (("report_drugs", "REPORT_DRUG_ID"), ("reactions", "REACTION_ID")):
        with (csv_dir / f"{name}.csv").open("w", encoding="utf-8", newline="") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow((primary_key, "REPORT_ID"))
            writer.writerows(enumerate(report_ids, start=1))
    return csv_dir


def test_loads_three_separate_dataframes(csv_dir):
    datasets = data_loader.load_datasets(csv_dir)

    assert set(datasets) == {"reports", "report_drugs", "reactions"}
    assert all(isinstance(frame, pd.DataFrame) for frame in datasets.values())
    assert datasets["reports"]["REPORT_ID"].tolist() == ["1", "2"]
    assert datasets["report_drugs"]["REPORT_DRUG_ID"].tolist() == [10]
    assert datasets["reactions"]["REACTION_ID"].tolist() == [20]


@pytest.mark.parametrize("dataset", ["reports", "report_drugs", "reactions"])
def test_preserves_adjacent_large_report_ids_as_text(large_report_ids_csv_dir, dataset):
    report_ids = data_loader.load_datasets(large_report_ids_csv_dir)[dataset]["REPORT_ID"]

    assert report_ids.dropna().nunique() == 2
    assert report_ids.dropna().tolist() == ["9007199254740992", "9007199254740993"]


@pytest.mark.parametrize("dataset", ["reports", "report_drugs", "reactions"])
def test_preserves_missing_report_ids(large_report_ids_csv_dir, dataset):
    report_ids = data_loader.load_datasets(large_report_ids_csv_dir)[dataset]["REPORT_ID"]

    assert report_ids.isna().tolist() == [False, False, True]


def test_loaded_adjacent_large_ids_count_as_distinct_reports(large_report_ids_csv_dir):
    reports = data_loader.load_datasets(large_report_ids_csv_dir)["reports"]

    summary = summarize_seriousness(reports)

    assert summary.total_reports == 2
    assert summary.invalid_id_rows == 1
    assert summary.duplicate_id_rows == 0
    assert summary.classification.set_index("seriousness")["count"].to_dict() == {
        "Serious": 1, "Not Serious": 1, "Unknown": 0,
    }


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
