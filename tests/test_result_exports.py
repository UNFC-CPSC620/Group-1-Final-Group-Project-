"""US12 acceptance tests: CSV export of aggregated, filter-aware results."""

import io

import pandas as pd
import pytest

from dashboard_fixtures import drugs_frame, reactions_frame, reports_frame


def exports():
    # Imported lazily so the RED run reports every specification separately.
    from src import result_exports

    return result_exports


@pytest.fixture
def datasets():
    reports = reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 34, "DATINTRECEIVED": "05-JAN-24",
         "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious", "HOSP_REQUIRED": 1,
         "OUTCOME_ENG": "Death"},
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": 70, "DATINTRECEIVED": "14-MAR-24",
         "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious",
         "OUTCOME_ENG": "Recovered/resolved"},
        {"REPORT_ID": 3, "GENDER_ENG": "Female", "AGE_Y": 18, "DATINTRECEIVED": "30-JUN-25",
         "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious", "OUTCOME_ENG": None},
    )
    return reports, drugs_frame((10, 1), (11, 2)), reactions_frame((20, 1), (21, 3))


def build_tables(datasets, criteria=None, description=None):
    from src.dashboard_overview import build_overview
    from src.patient_outcomes import summarize_outcomes
    from src.report_filters import ReportFilter, apply_filters

    filtered = apply_filters(*datasets, criteria or ReportFilter())
    overview = build_overview(filtered.reports, filtered.report_drugs, filtered.reactions)
    outcomes = summarize_outcomes(filtered.reports)
    return exports().export_tables(overview, outcomes, description or {})


def read_csv(data: bytes) -> pd.DataFrame:
    return pd.read_csv(io.BytesIO(data))


def test_exports_one_aggregated_table_per_result(datasets):
    tables = build_tables(datasets)

    assert list(tables) == ["summary", "seriousness_classification", "seriousness_criteria",
                            "report_association", "patient_outcomes"]


def test_tables_use_meaningful_column_names(datasets):
    tables = build_tables(datasets)

    assert list(tables["seriousness_classification"].columns) == [
        "Seriousness", "Distinct reports", "Percent of reports"]
    assert list(tables["seriousness_criteria"].columns) == [
        "Seriousness criterion", "Reports meeting criterion", "Percent of reports"]
    assert list(tables["report_association"].columns) == ["Report association", "Distinct reports"]
    assert list(tables["patient_outcomes"].columns) == [
        "Patient outcome", "Distinct reports", "Percent of reports", "Percent of known outcomes"]
    assert list(tables["summary"].columns) == ["Measure", "Value"]


def test_no_individual_records_or_identifiers_are_exported(datasets):
    tables = build_tables(datasets)

    for frame in tables.values():
        assert not {"REPORT_ID", "REPORT_NO", "REPORT_DRUG_ID", "REACTION_ID"} & set(frame.columns)
    assert len(tables["seriousness_classification"]) == 3
    assert len(tables["report_association"]) == 4


def test_exported_values_match_the_dashboard_summaries(datasets):
    tables = build_tables(datasets)
    classes = tables["seriousness_classification"].set_index("Seriousness")
    summary = tables["summary"].set_index("Measure")["Value"]

    assert classes.loc["Serious", "Distinct reports"] == 1
    assert classes.loc["Not Serious", "Percent of reports"] == pytest.approx(66.67)
    assert summary["Distinct reports"] == "3"


def test_exports_respect_the_active_filters(datasets):
    from src.report_filters import ReportFilter

    tables = build_tables(datasets, ReportFilter(genders=["Female"]),
                          {"Gender": "Female"})
    summary = tables["summary"].set_index("Measure")["Value"]
    outcomes = tables["patient_outcomes"].set_index("Patient outcome")

    assert summary["Distinct reports"] == "2"
    assert summary["Filter: Gender"] == "Female"
    assert outcomes["Distinct reports"].sum() == 2
    assert "Recovered/resolved" not in outcomes.index


def test_outcome_table_is_omitted_when_outcomes_are_unavailable(datasets):
    from src.dashboard_overview import build_overview

    overview = build_overview(*datasets)
    tables = exports().export_tables(overview, None, {})

    assert "patient_outcomes" not in tables


def test_csv_bytes_round_trip_with_headers_and_no_index(datasets):
    tables = build_tables(datasets)
    data = exports().to_csv_bytes(tables["report_association"])

    assert isinstance(data, bytes)
    assert data.decode("utf-8-sig").splitlines()[0] == "Report association,Distinct reports"
    pd.testing.assert_frame_equal(read_csv(data), tables["report_association"])


def test_combined_export_labels_each_row_with_its_table(datasets):
    tables = build_tables(datasets)
    combined = read_csv(exports().combined_csv_bytes(tables))

    assert list(combined.columns[:3]) == ["Table", "Category", "Measure"]
    assert set(combined["Table"]) == {"Summary", "Seriousness classification",
                                      "Seriousness criteria", "Report association",
                                      "Patient outcomes"}
    assert "REPORT_ID" not in combined.columns


def test_summary_reports_linked_record_counts_and_unlinked_rows():
    from src.dashboard_overview import build_overview

    reports = reports_frame({"REPORT_ID": "7", "SERIOUSNESS_CODE": "01"})
    overview = build_overview(reports, drugs_frame((1, "7"), (2, "999")),
                              reactions_frame((10, "0007"),))
    summary = exports().export_tables(overview, None, {})["summary"].set_index("Measure")["Value"]

    assert summary["Drug records (linked to a report)"] == "1"
    assert summary["Unlinked drug rows"] == "1"
    assert summary["Reaction records (linked to a report)"] == "1"
    assert summary["Unlinked reaction rows"] == "0"


def test_filter_description_records_undated_and_unknown_age_choices():
    # Review on #59: exports must say whether undated reports were kept.
    describe = exports().describe_filters
    selection = {"genders": ("Female",), "age_range": (18, 65), "include_unknown_age": False,
                 "date_range": ("2024-01-01", "2024-12-31"), "include_undated": True}

    description = describe(selection)

    assert description["Gender"] == "Female"
    assert description["Age (years)"] == "18-65, unknown age excluded"
    assert description["Initial receipt date"] == ("2024-01-01 to 2024-12-31, "
                                                   "reports without a date included")
    assert describe({**selection, "include_undated": False})["Initial receipt date"].endswith(
        "reports without a date excluded")
