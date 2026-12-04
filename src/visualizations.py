"""Plotly figures for the Streamlit dashboard."""

import plotly.graph_objects as go


def seriousness_classification_chart(classification):
    total = int(classification["denominator"].iloc[0]) if len(classification) else 0
    figure = go.Figure()
    if total == 0:
        figure.add_annotation(text="No reports match the current selection", showarrow=False)
        figure.update_layout(title="Seriousness classification (0 reports)")
        return figure
    figure.add_trace(go.Bar(
        x=list(classification["seriousness"]),
        y=list(classification["count"]),
        text=[f"{p:.1f}%" for p in classification["percent"]],
        textposition="outside",
    ))
    figure.update_layout(title=f"Seriousness classification ({total:,} reports)",
                         yaxis_title="Distinct reports")
    return figure


def seriousness_indicator_chart(indicators):
    total = int(indicators["denominator"].iloc[0]) if len(indicators) else 0
    figure = go.Figure()
    if total == 0:
        figure.add_annotation(text="No reports match the current selection", showarrow=False)
        figure.update_layout(title="Seriousness criteria (0 reports)")
        return figure
    ordered = indicators.sort_values("positive_percent")
    figure.add_trace(go.Bar(
        x=list(ordered["positive_percent"]),
        y=list(ordered["indicator"]),
        orientation="h",
        text=[f"{c:,}" for c in ordered["positive_count"]],
        textposition="outside",
    ))
    figure.update_layout(title=f"Reports meeting each seriousness criterion ({total:,} reports)",
                         xaxis_title="Share of distinct reports (%)")
    return figure
