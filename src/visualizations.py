"""Plotly figures for the Streamlit dashboard.

Figures take the tables produced by the analytical modules and never
recompute counts, so the charts always agree with the tested summaries.
"""

import pandas as pd
import plotly.graph_objects as go

EMPTY_MESSAGE = "No reports match the current selection"
# Extra axis room so labels printed outside the longest bar are never cut off.
_LABEL_HEADROOM = 1.2


def _denominator(table: pd.DataFrame) -> int:
    return int(table["denominator"].iloc[0]) if len(table) else 0


def _axis_range(values) -> list[float]:
    return [0, max(float(max(values, default=0)), 1.0) * _LABEL_HEADROOM]


def _empty_figure(title: str) -> go.Figure:
    figure = go.Figure()
    figure.add_annotation(text=EMPTY_MESSAGE, showarrow=False, font={"size": 16})
    figure.update_layout(title=f"{title} (0 reports)",
                         xaxis={"visible": False}, yaxis={"visible": False})
    return figure


def seriousness_classification_chart(classification: pd.DataFrame) -> go.Figure:
    """Vertical bars for Serious / Not Serious / Unknown in the given order."""
    title = "Seriousness classification"
    total = _denominator(classification)
    if total == 0:
        return _empty_figure(title)
    figure = go.Figure(go.Bar(
        x=list(classification["seriousness"]),
        y=list(classification["count"]),
        text=[f"{share:.1f}%" for share in classification["percent"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{x}: %{y:,} reports (%{text})<extra></extra>",
    ))
    figure.update_layout(title=f"{title} ({total:,} reports)", yaxis_title="Distinct reports",
                         yaxis_range=_axis_range(classification["count"]))
    return figure


def seriousness_indicator_chart(indicators: pd.DataFrame) -> go.Figure:
    """Horizontal bars of the share of reports meeting each criterion (can overlap)."""
    title = "Reports meeting each seriousness criterion"
    total = _denominator(indicators)
    if total == 0:
        return _empty_figure(title)
    ordered = indicators.sort_values("positive_percent")
    figure = go.Figure(go.Bar(
        x=list(ordered["positive_percent"]),
        y=list(ordered["indicator"]),
        orientation="h",
        text=[f"{count:,}" for count in ordered["positive_count"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x:.1f}% (%{text} reports)<extra></extra>",
    ))
    figure.update_layout(title=f"{title} ({total:,} reports)",
                         xaxis_title="Share of distinct reports (%)",
                         xaxis_range=_axis_range(ordered["positive_percent"]))
    return figure


def outcome_chart(table: pd.DataFrame) -> go.Figure:
    """Horizontal bars of distinct reports per outcome, first table row on top."""
    title = "Reported patient outcomes"
    total = _denominator(table)
    if total == 0:
        return _empty_figure(title)
    ordered = table.iloc[::-1]  # Plotly draws horizontal bars bottom-up
    figure = go.Figure(go.Bar(
        x=list(ordered["reports"]),
        y=list(ordered["outcome"]),
        orientation="h",
        text=[f"{share:.1f}%" for share in ordered["percent"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{y}: %{x:,} reports (%{text})<extra></extra>",
    ))
    figure.update_layout(title=f"{title} ({total:,} reports)", xaxis_title="Distinct reports",
                         xaxis_range=_axis_range(ordered["reports"]))
    return figure
