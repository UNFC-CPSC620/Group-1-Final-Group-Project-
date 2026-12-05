"""US12 acceptance tests: download buttons on the overview page."""

from pathlib import Path

import pytest

pytest.importorskip("plotly")
streamlit_testing = pytest.importorskip("streamlit.testing.v1")

from dashboard_fixtures import drugs_frame, reactions_frame, reports_frame, write_csv_dir


APP_PATH = str(Path(__file__).resolve().parents[1] / "app.py")


@pytest.fixture
def app(monkeypatch, tmp_path):
    reports = reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 34, "OUTCOME_ENG": "Death"},
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": 70, "OUTCOME_ENG": None},
    )
    write_csv_dir(tmp_path, reports, drugs_frame((10, 1)), reactions_frame((20, 2)))
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    return streamlit_testing.AppTest.from_file(APP_PATH, default_timeout=30).run()


def button_labels(app):
    return [button.proto.label for button in app.get("download_button")]


def test_overview_offers_csv_downloads(app):
    assert not app.exception
    labels = button_labels(app)

    assert "Download all results (CSV)" in labels
    assert "Patient outcomes (CSV)" in labels
    assert len(labels) == 6


def test_downloads_stay_available_after_filtering(app):
    app.sidebar.multiselect(key="gender_filter").set_value(["Male"]).run()

    assert not app.exception
    assert "Download all results (CSV)" in button_labels(app)
    assert any("filters" in item.value.lower() for item in app.caption
               if "export" in item.value.lower())
