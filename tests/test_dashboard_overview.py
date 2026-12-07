"""US05 acceptance tests: report-level overview indicators for the dashboard."""

import pandas as pd
import pytest

from dashboard_fixtures import INDICATORS, drugs_frame, reactions_frame, reports_frame


def build(reports, report_drugs, reactions):
    # Import inside the helper so a missing module produces genuine RED failures
    # for every specification instead of a single collection error.
    from src.dashboard_overview import build_overview

    return build_overview(reports, report_drugs, reactions)


@pytest.fixture
def datasets():
    reports = reports_frame(
        {"REPORT_ID": 1, "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious",
         "HOSP_REQUIRED": 1, "DATINTRECEIVED": "05-JAN-24"},
        {"REPORT_ID": 2, "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious",
         "DATINTRECEIVED": "14-MAR-24"},
        {"REPORT_ID": 3, "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious",
         "DEATH": 1, "DATINTRECEIVED": "31-DEC-25"},
        {"REPORT_ID": 4, "DATINTRECEIVED": None},
    )
    report_drugs = drugs_frame((10, 1), (11, 1), (12, 2), (13, 3))
    reactions = reactions_frame((20, 1), (21, 2), (22, 2), (23, 4))
    return reports, report_drugs, reactions


def test_counts_distinct_reports_and_record_totals(datasets):
    overview = build(*datasets)

    assert overview.total_reports == 4
    assert overview.drug_records == 4
    assert overview.reaction_records == 4


def test_duplicate_and_zero_padded_report_ids_are_counted_once():
    reports = reports_frame({"REPORT_ID": "0007"}, {"REPORT_ID": 7}, {"REPORT_ID": "7.0"},
                            {"REPORT_ID": 8})
    overview = build(reports, drugs_frame(), reactions_frame())

    assert overview.total_reports == 2


def test_report_association_breakdown_uses_distinct_reports(datasets):
    overview = build(*datasets)
    association = overview.association.set_index("association")["reports"].to_dict()

    assert association == {
        "Both drugs and reactions": 2,
        "Drugs only": 1,
        "Reactions only": 1,
        "Neither": 0,
    }
    assert sum(association.values()) == overview.total_reports


def test_association_ignores_child_records_without_a_known_report(datasets):
    reports, report_drugs, reactions = datasets
    orphan_drugs = pd.concat([report_drugs, drugs_frame((99, 999))], ignore_index=True)
    overview = build(reports, orphan_drugs, reactions)

    assert overview.association["reports"].sum() == overview.total_reports
    assert overview.drug_records == 5


def test_average_records_per_report(datasets):
    overview = build(*datasets)

    assert overview.drugs_per_report == pytest.approx(1.0)
    assert overview.reactions_per_report == pytest.approx(1.0)


def test_initial_receipt_date_range_ignores_missing_dates(datasets):
    overview = build(*datasets)

    assert overview.first_received == pd.Timestamp("2024-01-05")
    assert overview.last_received == pd.Timestamp("2025-12-31")


def test_date_range_is_none_when_column_is_absent(datasets):
    reports, report_drugs, reactions = datasets
    overview = build(reports.drop(columns="DATINTRECEIVED"), report_drugs, reactions)

    assert overview.first_received is None
    assert overview.last_received is None


def test_integrates_existing_seriousness_summary(datasets):
    overview = build(*datasets)
    counts = overview.seriousness.classification.set_index("seriousness")["count"].to_dict()

    assert overview.seriousness.total_reports == overview.total_reports
    assert counts == {"Serious": 2, "Not Serious": 1, "Unknown": 1}


def test_empty_datasets_produce_zero_indicators_without_errors():
    overview = build(reports_frame(), drugs_frame(), reactions_frame())

    assert overview.total_reports == 0
    assert overview.drugs_per_report == 0
    assert overview.reactions_per_report == 0
    assert overview.association["reports"].sum() == 0
    assert overview.first_received is None


def test_inputs_are_not_modified(datasets):
    copies = [frame.copy(deep=True) for frame in datasets]
    build(*datasets)

    for original, copy in zip(datasets, copies):
        pd.testing.assert_frame_equal(original, copy)


@pytest.mark.parametrize("table", ["reports", "report_drugs", "reactions"])
def test_missing_report_id_column_is_rejected(datasets, table):
    frames = dict(zip(("reports", "report_drugs", "reactions"), datasets))
    frames[table] = frames[table].drop(columns="REPORT_ID")

    with pytest.raises(ValueError, match="REPORT_ID"):
        build(frames["reports"], frames["report_drugs"], frames["reactions"])


def test_fixture_indicator_columns_match_seriousness_module():
    from src.seriousness import INDICATOR_LABELS

    assert set(INDICATORS) == set(INDICATOR_LABELS)


def test_record_counts_separate_raw_rows_from_rows_linked_to_known_reports():
    """Orphan and missing child keys stay visible as raw rows but are not linked records."""
    reports = reports_frame({"REPORT_ID": "7"})
    report_drugs = drugs_frame((1, "7"), (2, "999"), (3, None))
    reactions = reactions_frame((10, "0007"), (11, "999"))

    overview = build(reports, report_drugs, reactions)

    assert (overview.drug_records, overview.reaction_records) == (3, 2)
    assert (overview.linked_drug_records, overview.linked_reaction_records) == (1, 1)
    assert (overview.unlinked_drug_records, overview.unlinked_reaction_records) == (2, 1)


def test_per_report_averages_use_only_linked_records():
    reports = reports_frame({"REPORT_ID": "7"})
    report_drugs = drugs_frame((1, "7"), (2, "999"), (3, None))
    reactions = reactions_frame((10, "0007"), (11, "999"))

    overview = build(reports, report_drugs, reactions)

    assert overview.drugs_per_report == pytest.approx(1.0)
    assert overview.reactions_per_report == pytest.approx(1.0)
    assert overview.association.set_index("association").loc[
        "Both drugs and reactions", "reports"] == 1
