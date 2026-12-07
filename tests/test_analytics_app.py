"""End-to-end acceptance tests for the integrated US07–US10 dashboard."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from dashboard_fixtures import reports_frame, write_csv_dir

APP = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def app(monkeypatch, tmp_path):
    reports = reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 35, "DATINTRECEIVED": "05-JAN-24"},
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": 60, "DATINTRECEIVED": "15-MAR-2025"},
        {"REPORT_ID": 3, "GENDER_ENG": "Female", "AGE_Y": 25, "DATINTRECEIVED": "2025-04-15"},
        {"REPORT_ID": 4, "GENDER_ENG": "Female", "AGE_Y": 45, "DATINTRECEIVED": None},
    )
    drugs = pd.DataFrame([
        (1, 1, "Drug A", "Suspect"), (2, 1, "Drug A", "Concomitant"),
        (3, 2, "drug a", "Concomitant"), (4, 3, "Drug B", "Suspect"),
        (5, 999, "Orphan", "Suspect"), (6, 4, "Drug A", "Suspect"),
    ], columns=["REPORT_DRUG_ID", "REPORT_ID", "DRUGNAME", "DRUGINVOLV_ENG"])
    reactions = pd.DataFrame([
        (1, 1, "Headache", "Nervous system"), (2, 1, "Headache", "Nervous system"),
        (3, 2, "Nausea", "Gastrointestinal"), (4, 3, "Headache", "Nervous system"),
        (5, 999, "Orphan", "Orphan"),
    ], columns=["REACTION_ID", "REPORT_ID", "PT_NAME_ENG", "SOC_NAME_ENG"])
    write_csv_dir(tmp_path, reports, drugs, reactions)
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    return AppTest.from_file(APP, default_timeout=45).run()


def navigate(app, page):
    app.sidebar.radio[0].set_value(page).run()
    assert not app.exception
    return app


def metrics(app):
    return {item.label: item.value for item in app.metric}


def test_complete_navigation(app):
    assert list(app.sidebar.radio[0].options) == [
        "Overview", "Drug involvement", "Adverse reactions", "Reporting trends",
        "Drug–reaction co-reporting", "About the data",
    ]


def test_drug_involvement_counts_overlap_and_filters(app):
    navigate(app, "Drug involvement")
    assert metrics(app)["Suspect reports"] == "3"
    assert metrics(app)["Concomitant reports"] == "2"
    app.sidebar.multiselect(key="gender_filter").set_value(["Female"]).run()
    assert metrics(app)["Concomitant reports"] == "1"
    assert len(app.get("download_button")) >= 1


def test_reaction_rankings_use_distinct_report_denominator(app):
    navigate(app, "Adverse reactions")
    pt = app.dataframe[0].value
    assert pt.iloc[0]["preferred_term"] == "Headache"
    assert pt.iloc[0]["report_count"] == 2
    assert pt.iloc[0]["denominator"] == 4
    assert pt.iloc[0]["percent"] == 50
    app.sidebar.multiselect(key="gender_filter").set_value(["Male"]).run()
    assert app.dataframe[0].value.iloc[0]["preferred_term"] == "Nausea"
    assert app.dataframe[0].value.iloc[0]["denominator"] == 1


def test_trends_count_four_digit_dates_and_undated_reports(app):
    navigate(app, "Reporting trends")
    assert metrics(app)["Dated reports"] == "3"
    assert metrics(app)["Undated reports"] == "1"
    assert app.dataframe[1].value.set_index("year")["report_count"].to_dict() == {2024: 1, 2025: 2}


def test_co_reporting_role_selection_and_denominator(app):
    navigate(app, "Drug–reaction co-reporting")
    assert app.selectbox(key="product").options == ["Drug A", "Drug B"]
    assert metrics(app)["Product reports"] == "3"
    assert metrics(app)["Reports with named reactions"] == "2"
    assert set(app.dataframe[0].value["denominator"]) == {3}
    app.selectbox(key="involvement").set_value("suspect").run()
    assert metrics(app)["Product reports"] == "2"
    assert list(app.dataframe[0].value["preferred_term"]) == ["Headache"]
    assert len(app.get("download_button")) >= 1


def test_co_reporting_empty_cohort_is_safe(app):
    navigate(app, "Drug–reaction co-reporting")
    app.sidebar.multiselect(key="gender_filter").set_value([]).run()
    assert not app.exception
    assert metrics(app)["Product reports"] == "0"
    assert app.dataframe[0].value.empty
    assert any("No reports" in item.value for item in app.warning)
