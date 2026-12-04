"""US06 acceptance tests: sidebar filters update the Streamlit overview."""

from pathlib import Path

import pytest

pytest.importorskip("plotly")
streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from dashboard_fixtures import drugs_frame, reactions_frame, reports_frame, write_csv_dir


APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def app(monkeypatch, tmp_path):
    reports = reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 34, "DATINTRECEIVED": "05-JAN-24",
         "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious"},
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": 70, "DATINTRECEIVED": "14-MAR-24",
         "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious"},
        {"REPORT_ID": 3, "GENDER_ENG": "Female", "AGE_Y": 18, "DATINTRECEIVED": "30-JUN-25",
         "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious"},
    )
    write_csv_dir(tmp_path, reports, drugs_frame((10, 1), (11, 2)), reactions_frame((20, 3),))
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    return streamlit_testing.AppTest.from_file(APP_PATH, default_timeout=30).run()


def total(app):
    return {metric.label: metric.value for metric in app.metric}["Distinct reports"]


def test_sidebar_offers_gender_age_and_date_filters(app):
    assert not app.exception
    assert app.sidebar.multiselect(key="gender_filter").options == ["Female", "Male"]
    assert app.sidebar.slider(key="age_filter").value == (18, 70)
    assert app.sidebar.checkbox(key="unknown_age_filter").value is True
    assert len(app.sidebar.date_input(key="date_filter").value) == 2


def test_changing_a_filter_updates_the_overview(app):
    app.sidebar.multiselect(key="gender_filter").set_value(["Female"]).run()

    assert not app.exception
    assert total(app) == "2"
    assert any("2 of 3 reports" in item.value for item in app.markdown)


def test_age_filter_updates_the_overview(app):
    app.sidebar.slider(key="age_filter").set_value((30, 70)).run()

    assert total(app) == "2"


def test_empty_selection_shows_a_warning_instead_of_failing(app):
    app.sidebar.multiselect(key="gender_filter").set_value([]).run()

    assert not app.exception
    assert any("No reports match" in warning.value for warning in app.warning)
    assert total(app) == "0"
