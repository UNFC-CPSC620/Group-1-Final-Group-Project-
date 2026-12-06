"""Load and validate the input datasets."""

from pathlib import Path

import pandas as pd


_REQUIRED_COLUMNS = {
    "reports": frozenset({"REPORT_ID", "REPORT_NO"}),
    "report_drugs": frozenset({"REPORT_DRUG_ID", "REPORT_ID"}),
    "reactions": frozenset({"REACTION_ID", "REPORT_ID"}),
}


def load_datasets(data_dir: Path) -> dict[str, pd.DataFrame]:
    """Read and validate the three CSVs, returning DataFrames keyed by file stem.

    Read REPORT_ID as a string to preserve precision and REPORT_NO as a
    string to preserve leading zeros.
    Raise FileNotFoundError for a missing CSV and ValueError if required
    columns are missing.
    """
    datasets: dict[str, pd.DataFrame] = {}
    for name, required_columns in _REQUIRED_COLUMNS.items():
        csv_path = data_dir / f"{name}.csv"
        dtype = {"REPORT_ID": "string"}
        if name == "reports":
            dtype["REPORT_NO"] = "string"
        frame = pd.read_csv(csv_path, dtype=dtype)
        missing_columns = required_columns.difference(frame.columns)
        if missing_columns:
            missing_names = ", ".join(sorted(missing_columns))
            raise ValueError(f"{csv_path.name} is missing required columns: {missing_names}")
        datasets[name] = frame

    return datasets
