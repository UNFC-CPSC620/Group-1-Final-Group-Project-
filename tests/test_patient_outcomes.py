"""US11 acceptance tests: reported patient outcomes summarized by distinct report."""

import pandas as pd
import pytest

from dashboard_fixtures import reports_frame


def summarize(reports):
    # Imported lazily so the RED run reports every specification separately.
    from src.patient_outcomes import summarize_outcomes

    return summarize_outcomes(reports)


def as_dict(summary, column="reports"):
    return summary.table.set_index("outcome")[column].to_dict()


@pytest.fixture
def reports():
    return reports_frame(
        {"REPORT_ID": 1, "OUTCOME_ENG": "Recovered/resolved"},
        {"REPORT_ID": 2, "OUTCOME_ENG": "Recovered/resolved"},
        {"REPORT_ID": 3, "OUTCOME_ENG": "Not yet recovered"},
        {"REPORT_ID": 4, "OUTCOME_ENG": "Death"},
        {"REPORT_ID": 5, "OUTCOME_ENG": "Unknown"},
        {"REPORT_ID": 6, "OUTCOME_ENG": None},
        {"REPORT_ID": 7, "OUTCOME_ENG": "   "},
        {"REPORT_ID": 8, "OUTCOME_ENG": "Recovered/resolved"},
    )


def test_counts_each_outcome_once_per_distinct_report(reports):
    summary = summarize(reports)

    assert summary.total_reports == 8
    assert as_dict(summary) == {
        "Recovered/resolved": 3,
        "Not yet recovered": 1,
        "Death": 1,
        "Unknown": 1,
        "Not reported": 2,
    }


def test_duplicate_rows_for_a_report_are_counted_once():
    reports = reports_frame(
        {"REPORT_ID": "0001", "OUTCOME_ENG": "Death"},
        {"REPORT_ID": 1, "OUTCOME_ENG": "death"},
        {"REPORT_ID": 2, "OUTCOME_ENG": "Recovered/resolved"},
    )
    summary = summarize(reports)

    assert summary.total_reports == 2
    assert as_dict(summary) == {"Death": 1, "Recovered/resolved": 1,
                                "Unknown": 0, "Not reported": 0}


def test_conflicting_outcomes_for_one_report_are_unknown():
    reports = reports_frame(
        {"REPORT_ID": 1, "OUTCOME_ENG": "Death"},
        {"REPORT_ID": 1, "OUTCOME_ENG": "Recovered/resolved"},
    )

    assert as_dict(summarize(reports))["Unknown"] == 1


def test_a_known_outcome_beats_a_missing_duplicate_row():
    reports = reports_frame(
        {"REPORT_ID": 1, "OUTCOME_ENG": None},
        {"REPORT_ID": 1, "OUTCOME_ENG": "Death"},
    )

    assert as_dict(summarize(reports))["Death"] == 1


def test_percentages_use_all_distinct_reports(reports):
    percent = as_dict(summarize(reports), "percent")

    assert percent["Recovered/resolved"] == pytest.approx(37.5)
    assert percent["Not reported"] == pytest.approx(25.0)
    assert sum(percent.values()) == pytest.approx(100.0)


def test_share_of_known_outcomes_excludes_unknown_and_missing(reports):
    known = as_dict(summarize(reports), "percent_of_known")

    assert known["Recovered/resolved"] == pytest.approx(60.0)
    assert known["Death"] == pytest.approx(20.0)
    assert pd.isna(known["Unknown"])
    assert pd.isna(known["Not reported"])


def test_known_outcomes_are_ordered_by_frequency_then_unknown_and_missing_last(reports):
    order = list(summarize(reports).table["outcome"])

    assert order[0] == "Recovered/resolved"
    assert order[-2:] == ["Unknown", "Not reported"]


def test_invalid_report_ids_are_excluded_and_counted():
    reports = reports_frame(
        {"REPORT_ID": None, "OUTCOME_ENG": "Death"},
        {"REPORT_ID": "abc", "OUTCOME_ENG": "Death"},
        {"REPORT_ID": 3, "OUTCOME_ENG": "Death"},
    )
    summary = summarize(reports)

    assert summary.total_reports == 1
    assert summary.invalid_id_rows == 2


def test_empty_reports_give_zero_counts_and_percentages():
    summary = summarize(reports_frame())

    assert summary.total_reports == 0
    assert as_dict(summary) == {"Unknown": 0, "Not reported": 0}
    assert as_dict(summary, "percent") == {"Unknown": 0.0, "Not reported": 0.0}


def test_missing_outcome_column_is_rejected(reports):
    with pytest.raises(ValueError, match="OUTCOME_ENG"):
        summarize(reports.drop(columns="OUTCOME_ENG"))


def test_input_is_not_modified(reports):
    original = reports.copy(deep=True)
    summarize(reports)

    pd.testing.assert_frame_equal(reports, original)


def test_outcome_chart_draws_counts_in_table_order(reports):
    go = pytest.importorskip("plotly.graph_objects")
    from src.visualizations import outcome_chart

    summary = summarize(reports)
    figure = outcome_chart(summary.table)

    assert isinstance(figure, go.Figure)
    assert list(figure.data[0].y) == list(summary.table["outcome"])[::-1]
    assert "8" in figure.layout.title.text


def test_outcome_chart_leaves_room_for_value_labels(reports):
    pytest.importorskip("plotly.graph_objects")
    from src.visualizations import outcome_chart

    figure = outcome_chart(summarize(reports).table)

    assert figure.data[0].cliponaxis is False
    assert figure.layout.xaxis.range[1] >= 3 * 1.15
