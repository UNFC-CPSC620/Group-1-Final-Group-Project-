"""US05 acceptance tests: seriousness visualizations used by the overview page."""

import pandas as pd
import pytest

go = pytest.importorskip("plotly.graph_objects")


def classification():
    return pd.DataFrame({
        "seriousness": ["Serious", "Not Serious", "Unknown"],
        "count": [6, 3, 1],
        "percent": [60.0, 30.0, 10.0],
        "denominator": [10, 10, 10],
    })


def indicators():
    return pd.DataFrame({
        "column": ["HOSP_REQUIRED", "DEATH"],
        "indicator": ["Hospitalization required", "Death"],
        "positive_count": [4, 1],
        "positive_percent": [40.0, 10.0],
        "denominator": [10, 10],
    })


def test_classification_chart_preserves_category_order_and_counts():
    from src.visualizations import seriousness_classification_chart

    figure = seriousness_classification_chart(classification())

    assert isinstance(figure, go.Figure)
    assert list(figure.data[0].x) == ["Serious", "Not Serious", "Unknown"]
    assert list(figure.data[0].y) == [6, 3, 1]


def test_classification_chart_states_the_report_denominator():
    from src.visualizations import seriousness_classification_chart

    figure = seriousness_classification_chart(classification())

    assert "10" in figure.layout.title.text
    assert "report" in figure.layout.title.text.lower()


def test_indicator_chart_is_horizontal_and_sorted_by_share():
    from src.visualizations import seriousness_indicator_chart

    figure = seriousness_indicator_chart(indicators())
    bars = figure.data[0]

    assert bars.orientation == "h"
    # Plotly draws horizontal bars bottom-up: the largest share ends up on top.
    assert list(bars.y) == ["Death", "Hospitalization required"]
    assert list(bars.x) == [10.0, 40.0]


def test_charts_show_a_message_instead_of_bars_when_no_reports_match():
    from src.visualizations import seriousness_classification_chart, seriousness_indicator_chart

    empty_class = classification().assign(count=0, percent=0.0, denominator=0)
    empty_ind = indicators().assign(positive_count=0, positive_percent=0.0, denominator=0)

    for figure in (seriousness_classification_chart(empty_class),
                   seriousness_indicator_chart(empty_ind)):
        assert len(figure.data) == 0
        assert "No reports" in figure.layout.annotations[0].text


def test_value_labels_have_room_inside_the_plot_area():
    """Outside labels on the longest bar must not be clipped at the chart edge."""
    from src.visualizations import seriousness_classification_chart, seriousness_indicator_chart

    vertical = seriousness_classification_chart(classification())
    horizontal = seriousness_indicator_chart(indicators())

    assert vertical.data[0].cliponaxis is False
    assert horizontal.data[0].cliponaxis is False
    assert vertical.layout.yaxis.range[1] >= 6 * 1.15
    assert horizontal.layout.xaxis.range[1] >= 40.0 * 1.15
