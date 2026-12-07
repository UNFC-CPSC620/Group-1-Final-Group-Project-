"""US05 acceptance tests: the Streamlit overview page runs end to end."""

from pathlib import Path

import pytest

pytest.importorskip("plotly")
streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from dashboard_fixtures import drugs_frame, reactions_frame, reports_frame, write_csv_dir


APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")
APP_TIMEOUT = 30


@pytest.fixture
def data_dir(tmp_path):
    reports = reports_frame(
        {"REPORT_ID": 1, "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious",
         "HOSP_REQUIRED": 1, "DATINTRECEIVED": "05-JAN-24"},
        {"REPORT_ID": 2, "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious",
         "DATINTRECEIVED": "14-MAR-25"},
        {"REPORT_ID": 3, "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious",
         "DEATH": 1, "DATINTRECEIVED": "31-DEC-25"},
    )
    return write_csv_dir(tmp_path, reports, drugs_frame((10, 1), (11, 2)),
                         reactions_frame((20, 1), (21, 3)))


def run_app(monkeypatch, data_dir):
    monkeypatch.setenv("CV_DATA_DIR", str(data_dir))
    app = streamlit_testing.AppTest.from_file(APP_PATH, default_timeout=APP_TIMEOUT)
    return app.run()


def test_overview_runs_and_shows_distinct_report_total(monkeypatch, data_dir):
    app = run_app(monkeypatch, data_dir)

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Distinct reports"] == "3"


def test_overview_displays_analytical_disclaimer(monkeypatch, data_dir):
    app = run_app(monkeypatch, data_dir)
    text = " ".join(item.value for item in [*app.caption, *app.markdown, *app.info])

    assert "causation" in text.lower()


def test_sidebar_navigation_offers_overview_and_about_pages(monkeypatch, data_dir):
    app = run_app(monkeypatch, data_dir)
    navigation = app.sidebar.radio[0]

    assert list(navigation.options) == ["Overview", "Reporting trends", "About the data"]
    navigation.set_value("About the data").run()
    assert not app.exception


def test_about_page_explains_how_drug_and_reaction_records_are_counted(monkeypatch, data_dir):
    app = run_app(monkeypatch, data_dir)
    app.sidebar.radio[0].set_value("About the data").run()
    text = " ".join(item.value for item in app.markdown).lower()

    assert "rows" in text
    assert "linked" in text


def test_missing_data_files_show_guidance_instead_of_crashing(monkeypatch, tmp_path):
    app = run_app(monkeypatch, tmp_path)

    assert not app.exception
    assert any("reports.csv" in error.value for error in app.error)
