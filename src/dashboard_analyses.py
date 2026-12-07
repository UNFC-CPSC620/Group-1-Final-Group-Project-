"""Filtered analytics pages (US07–US10) and their aggregate-only exports."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from .analytics import analyze_drug_involvement
from .co_reporting import available_products, summarize_co_reporting, DRUG_COLUMNS, REACTION_COLUMNS
from .reaction_analysis import summarize_reactions
from .reporting_trends import summarize_reporting_trends
from .result_exports import to_csv_bytes


def analysis_pages(datasets):
    """Offer analyses supported by the provided extract."""
    drugs = set(datasets["report_drugs"].columns)
    reactions = set(datasets["reactions"].columns)
    pages = []
    if DRUG_COLUMNS <= drugs:
        pages.append("Drug involvement")
    if REACTION_COLUMNS | {"SOC_NAME_ENG"} <= reactions:
        pages.append("Adverse reactions")
    if "DATINTRECEIVED" in datasets["reports"]:
        pages.append("Reporting trends")
    if DRUG_COLUMNS <= drugs and REACTION_COLUMNS <= reactions:
        pages.append("Drug–reaction co-reporting")
    return pages


def _export(table, filename, description):
    """Attach active selection to the aggregate table (including empty results)."""
    frame = table.copy()
    if frame.empty:
        frame = pd.DataFrame([{col: None for col in frame.columns}])
        frame["Status"] = "No matching results"
    for name, value in description.items():
        frame[f"Filter: {name}"] = value
    st.download_button(f"Download {filename.replace('_', ' ')} (CSV)",
                       to_csv_bytes(frame), file_name=f"{filename}.csv", mime="text/csv")


def _ranked_chart(table, label, title):
    if table.empty:
        st.info("No matching ranked results.")
        return
    rows = table.iloc[::-1]
    fig = go.Figure(go.Bar(x=list(rows["report_count"]), y=list(rows[label]),
                           orientation="h", customdata=list(rows["percent"]),
                           hovertemplate="%{y}: %{x:,} reports (%{customdata:.1f}%)<extra></extra>"))
    fig.update_layout(title=title, xaxis_title="Distinct reports",
                      height=max(350, 25 * len(rows) + 100))
    st.plotly_chart(fig)


def render_drug_involvement(filtered, description):
    st.header("Drug involvement")
    result = analyze_drug_involvement(filtered.report_drugs)
    total = filtered.matched_reports
    counts = pd.DataFrame({
        "role": ["Suspect", "Concomitant"],
        "report_count": [result["suspect_reports"], result["concomitant_reports"]],
        "distinct_product_labels": [len(result["suspect_drugs"]), len(result["concomitant_drugs"])],
        "denominator": total,
    })
    counts["percent"] = counts["report_count"] / total * 100 if total else 0.0
    left, right = st.columns(2)
    left.metric("Suspect reports", f"{result['suspect_reports']:,}")
    right.metric("Concomitant reports", f"{result['concomitant_reports']:,}")
    st.caption("The same report may include suspect and concomitant drugs. Counts overlap; "
               "a suspect role is not proof of causation.")
    _ranked_chart(counts, "role", "Reports by reported involvement")
    st.dataframe(counts, hide_index=True)
    with st.expander("Distinct product labels by involvement"):
        st.write("Suspect products")
        st.dataframe(pd.DataFrame({"product": result["suspect_drugs"]}), hide_index=True)
        st.write("Concomitant products")
        st.dataframe(pd.DataFrame({"product": result["concomitant_drugs"]}), hide_index=True)
    _export(counts, "drug_involvement", description)
    for role in ("suspect", "concomitant"):
        _export(pd.DataFrame({"product": result[f"{role}_drugs"]}), f"{role}_products", description)


def render_reactions(filtered, description):
    st.header("Adverse reactions")
    top_n = st.slider("Top ranked terms / classes", 5, 30, 10, key="reaction_top_n")
    result = summarize_reactions(filtered.reactions, report_ids=filtered.report_ids, top_n=top_n)
    left, right, third = st.columns(3)
    left.metric("Reports with reactions", f"{result.reports_with_reactions:,}")
    right.metric("Distinct preferred terms", f"{result.unique_preferred_terms:,}")
    third.metric("Distinct organ classes", f"{result.unique_system_organ_classes:,}")
    st.caption("Shares use all selected distinct reports, even those without reactions; "
               "one report may contribute to multiple preferred terms and system organ classes.")
    for table, column, title, filename in (
        (result.preferred_terms, "preferred_term", "Preferred terms (PT)", "preferred_terms"),
        (result.system_organ_classes, "system_organ_class", "System organ classes (SOC)", "organ_classes"),
    ):
        st.subheader(title)
        _ranked_chart(table, column, title)
        st.dataframe(table, hide_index=True)
        _export(table, filename, {**description, "Top N": top_n})


def render_trends(filtered, description):
    st.header("Reporting trends")
    start, end = filtered.period or (None, None)
    result = summarize_reporting_trends(filtered.reports, start_date=start, end_date=end)
    a, b, c = st.columns(3)
    a.metric("Dated reports", f"{result.selected_reports:,}")
    b.metric("Undated reports", f"{result.undated_reports:,}")
    c.metric("Conflicting receipt dates", f"{result.conflicting_date_reports:,}")
    st.caption("Counts use initial receipt date, not the date of a reaction. Undated and "
               "conflicting reports are excluded from the time series. Partial months or years "
               "are not comparable to complete periods; missing month-over-month percentages "
               "mean no positive prior-month denominator.")
    if not result.monthly.empty:
        fig = go.Figure(go.Scatter(x=list(result.monthly["month_start"]),
                                   y=list(result.monthly["report_count"]),
                                   mode="lines+markers"))
        fig.update_layout(title="Monthly reporting activity", xaxis_title="Month",
                          yaxis_title="Distinct reports")
        st.plotly_chart(fig)
    st.dataframe(result.monthly, hide_index=True)
    st.dataframe(result.annual, hide_index=True)
    _export(result.monthly, "monthly_trends", description)
    _export(result.annual, "annual_trends", description)


def render_co_reporting(filtered, description):
    st.header("Drug–reaction co-reporting")
    involvement = st.selectbox("Reported drug involvement", ["combined", "suspect", "concomitant"],
                               key="involvement")
    products = available_products(filtered.report_drugs, involvement=involvement)
    product = st.selectbox("Product", products, key="product", disabled=not products)
    top_n = st.slider("Top ranked reactions", 5, 30, 10, key="co_reporting_top_n")
    result = summarize_co_reporting(filtered.report_drugs, filtered.reactions, product=product,
                                    involvement=involvement, top_n=top_n)
    a, b = st.columns(2)
    a.metric("Product reports", f"{result.total_product_reports:,}")
    b.metric("Reports with named reactions", f"{result.reports_with_ranked_reactions:,}")
    st.caption("Rankings show reactions co-reported with the product, not reactions caused by it. "
               "The denominator is all eligible reports naming the product, including reports "
               "without a named reaction. Multiple terms can occur in one report.")
    if not products:
        st.warning("No reports with an eligible named product match this selection.")
    _ranked_chart(result.ranking, "preferred_term", "Co-reported preferred terms")
    st.dataframe(result.ranking, hide_index=True)
    _export(result.ranking, "co_reporting", {**description, "Product": product or "None",
                                            "Involvement": involvement, "Top N": top_n,
                                            "Product reports": result.total_product_reports})


RENDERERS = {
    "Drug involvement": render_drug_involvement,
    "Adverse reactions": render_reactions,
    "Reporting trends": render_trends,
    "Drug–reaction co-reporting": render_co_reporting,
}
