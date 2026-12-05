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


def run_app(monkeypatch, tmp_path, reports):
    write_csv_dir(tmp_path, reports, drugs_frame((10, 1),), reactions_frame((20, 1),))
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    return streamlit_testing.AppTest.from_file(APP_PATH, default_timeout=30).run()


def test_a_dataset_with_one_fixed_age_does_not_crash(monkeypatch, tmp_path):
    # Review on #59: equal slider bounds raised "min_value and max_value ... must not be equal".
    app = run_app(monkeypatch, tmp_path, reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 40, "DATINTRECEIVED": "05-JAN-24",
         "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious"}))

    assert not app.exception
    assert not [slider for slider in app.sidebar.slider if slider.key == "age_filter"]
    assert any("40 years" in item.value for item in app.sidebar.caption)
    assert app.sidebar.checkbox(key="unknown_age_filter").value is True
    assert total(app) == "1"


def test_a_fixed_age_still_lets_unknown_ages_be_excluded(monkeypatch, tmp_path):
    app = run_app(monkeypatch, tmp_path, reports_frame(
        {"REPORT_ID": 1, "AGE_Y": 40, "DATINTRECEIVED": "05-JAN-24", "SERIOUSNESS_CODE": "01"},
        {"REPORT_ID": 2, "AGE_Y": None, "DATINTRECEIVED": "06-JAN-24", "SERIOUSNESS_CODE": "02"}))

    assert total(app) == "2"
    app.sidebar.checkbox(key="unknown_age_filter").uncheck().run()

    assert not app.exception
    assert total(app) == "1"


def test_undated_reports_are_included_by_default_and_can_be_excluded(monkeypatch, tmp_path):
    app = run_app(monkeypatch, tmp_path, reports_frame(
        {"REPORT_ID": 1, "AGE_Y": 40, "DATINTRECEIVED": "05-JAN-24", "SERIOUSNESS_CODE": "01"},
        {"REPORT_ID": 2, "AGE_Y": 50, "DATINTRECEIVED": None, "SERIOUSNESS_CODE": "02"}))

    undated = app.sidebar.checkbox(key="undated_filter")
    assert undated.value is True
    assert "1 report" in undated.label
    assert total(app) == "2"

    undated.uncheck().run()
    assert total(app) == "1"


def test_data_quality_shows_source_and_selected_columns(app):
    app.sidebar.multiselect(key="gender_filter").set_value(["Female"]).run()

    quality = app.dataframe[-1].value.set_index("Measure")

    assert list(quality.columns) == ["Source data", "Selected reports"]
    assert quality.loc["Reports without a receipt date"].tolist() == [0, 0]
