"""Load and validate the input datasets."""

from pathlib import Path

import pandas as pd


def load_datasets(data_dir: Path) -> dict[str, pd.DataFrame]:
    """Read the three CSVs and check that each has its required columns."""
    required_columns = {
        "reports": {"REPORT_ID", "REPORT_NO"},
        "report_drugs": {"REPORT_DRUG_ID", "REPORT_ID"},
        "reactions": {"REACTION_ID", "REPORT_ID"},
    }
    datasets = {}
    for name, columns in required_columns.items():
        csv_path = data_dir / f"{name}.csv"
        dtype = {"REPORT_NO": "string"} if name == "reports" else None
        frame = pd.read_csv(csv_path, dtype=dtype)
        missing_columns = columns.difference(frame.columns)
        if missing_columns:
            missing_names = ", ".join(sorted(missing_columns))
            raise ValueError(f"{csv_path.name} is missing required columns: {missing_names}")
        datasets[name] = frame

    return datasets
