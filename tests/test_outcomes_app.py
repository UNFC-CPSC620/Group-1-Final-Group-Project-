"""US11 acceptance tests: the overview page shows patient outcomes that follow the filters."""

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
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": 70, "OUTCOME_ENG": "Recovered/resolved"},
        {"REPORT_ID": 3, "GENDER_ENG": "Female", "AGE_Y": 18, "OUTCOME_ENG": None},
    )
    write_csv_dir(tmp_path, reports, drugs_frame((10, 1)), reactions_frame((20, 1)))
    monkeypatch.setenv("CV_DATA_DIR", str(tmp_path))
    return streamlit_testing.AppTest.from_file(APP_PATH, default_timeout=30).run()


def outcome_table(app):
    tables = [frame.value for frame in app.dataframe if "outcome" in frame.value.columns]
    assert tables, "patient outcome table not displayed"
    return tables[0].set_index("outcome")


def test_overview_shows_patient_outcome_counts_and_percentages(app):
    assert not app.exception
    table = outcome_table(app)

    assert table.loc["Death", "reports"] == 1
    assert table.loc["Not reported", "reports"] == 1
    assert "percent" in table.columns
    assert any(item.value == "Patient outcomes" for item in app.subheader)


def test_patient_outcomes_follow_the_active_filters(app):
    app.sidebar.multiselect(key="gender_filter").set_value(["Male"]).run()
    table = outcome_table(app)

    assert table["reports"].sum() == 1
    assert table.loc["Recovered/resolved", "reports"] == 1
