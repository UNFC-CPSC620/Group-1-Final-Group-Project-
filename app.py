"""Streamlit entry point: python -m streamlit run app.py"""

import os
from pathlib import Path

import streamlit as st

from src.dashboard_analyses import analysis_pages, RENDERERS
from src.data_cleaning import clean_datasets
from src.data_validation import validate_datasets
from src.dashboard_overview import DashboardOverview, build_overview
from src.data_loader import load_datasets
from src.patient_outcomes import OUTCOME_COLUMN, OutcomeSummary, summarize_outcomes
from src.result_exports import (TABLE_TITLES, combined_csv_bytes, describe_filters,
                                export_tables, to_csv_bytes)
from src.report_filters import (FilterOptions, ReportFilter, apply_filters, filter_options,
                                quality_counts, quality_table)
from src.visualizations import (
    outcome_chart,
    seriousness_classification_chart,
    seriousness_indicator_chart,
)

DISCLAIMER = (
    "Suspected adverse reaction reports do not establish causation, incidence "
    "or individual risk. Counts reflect reporting activity only."
)
# CV_DATA_DIR lets tests (and teammates) point the app at another folder.
DATA_DIR = Path(os.environ.get("CV_DATA_DIR", Path(__file__).parent / "data"))


@st.cache_data(show_spinner="Loading Canada Vigilance data...")
def load(path: str):
    return load_datasets(Path(path))


@st.cache_resource(show_spinner="Cleaning source data...")
def prepared(path: str):
    raw = load(path)
    names = ("reports", "report_drugs", "reactions")
    return dict(zip(names, clean_datasets(*(raw[name] for name in names))))


@st.cache_resource(show_spinner=False)
def options_for(path: str) -> FilterOptions:
    return filter_options(prepared(path)["reports"])


@st.cache_resource(show_spinner=False)
def source_quality(path: str) -> list[int]:
    datasets = load(path)
    return quality_counts(datasets["reports"], datasets["report_drugs"], datasets["reactions"])


# Use a small bounded cache keyed by criteria, not the large DataFrames.
@st.cache_resource(show_spinner="Updating cohort...", max_entries=4)
def selected_data(path: str, genders, age_range, include_unknown_age, date_range,
                  include_undated):
    datasets = prepared(path)
    criteria = ReportFilter(genders=None if genders is None else list(genders),
                            age_range=age_range, include_unknown_age=include_unknown_age,
                            date_range=date_range, include_undated=include_undated)
    return apply_filters(datasets["reports"], datasets["report_drugs"],
                         datasets["reactions"], criteria)


@st.cache_resource(show_spinner="Updating results...", max_entries=8)
def summarize_selection(path: str, **selection):
    filtered = selected_data(path, **selection)
    overview = build_overview(filtered.reports, filtered.report_drugs, filtered.reactions)
    outcomes = (summarize_outcomes(filtered.reports)
                if OUTCOME_COLUMN in filtered.reports.columns else None)
    raw = load(path)
    quality = quality_table(raw["reports"], raw["report_drugs"], raw["reactions"],
                            filtered, source_counts=source_quality(path))
    return filtered.matched_reports, filtered.total_reports, overview, outcomes, quality


def load_or_stop(path: Path):
    """Load the CSVs or show actionable guidance and stop this run."""
    try:
        return prepared(str(path))
    except FileNotFoundError as error:
        st.error(f"Data files not found in {path}. Place reports.csv, report_drugs.csv "
                 f"and reactions.csv in the data folder. ({error})")
    except ValueError as error:
        st.error(f"The data files could not be validated: {error}")
    st.stop()


def _age_bounds(options: FilterOptions) -> tuple[int, int]:
    low, high = int(options.min_age), int(options.max_age)
    return low, high if high == options.max_age else high + 1


def _plural(count: int) -> str:
    return f"{count:,} report{'' if count == 1 else 's'}"


def sidebar_filters(options: FilterOptions) -> dict:
    """Draw only the filters the data supports and return the selection."""
    st.sidebar.header("Filters")
    selection = {"genders": None, "age_range": None, "include_unknown_age": True,
                 "date_range": None, "include_undated": True}
    if options.genders is not None:
        selection["genders"] = tuple(st.sidebar.multiselect(
            "Gender", options.genders, default=options.genders, key="gender_filter"))
    if options.min_age is not None:
        low, high = _age_bounds(options)
        if low == high:
            # A slider needs two different bounds; one known age needs no range.
            st.sidebar.caption(f"Age: every report with a known age is {low} years.")
            selection["age_range"] = (low, high)
        else:
            selection["age_range"] = st.sidebar.slider("Age (years)", low, high, (low, high),
                                                       key="age_filter")
        selection["include_unknown_age"] = st.sidebar.checkbox(
            f"Include reports with unknown age ({_plural(options.unknown_age_reports)})", True,
            key="unknown_age_filter")
    if options.first_date is not None:
        first, last = options.first_date.date(), options.last_date.date()
        picked = st.sidebar.date_input("Initial receipt date", (first, last), first, last,
                                       key="date_filter")
        # While a user is choosing a new range the widget briefly holds one date.
        if len(picked) == 2:
            selection["date_range"] = tuple(picked)
        selection["include_undated"] = st.sidebar.checkbox(
            f"Include reports without a receipt date ({_plural(options.undated_reports)})", True,
            key="undated_filter")
    return selection


def render_kpis(overview: DashboardOverview) -> None:
    serious = overview.seriousness.classification.set_index("seriousness")
    columns = st.columns(4)
    columns[0].metric("Distinct reports", f"{overview.total_reports:,}")
    columns[1].metric("Drug records", f"{overview.linked_drug_records:,}",
                      help=f"Rows linked to a known report; {overview.drugs_per_report:.2f} per "
                           f"report. {overview.unlinked_drug_records:,} unlinked rows excluded.")
    columns[2].metric("Reaction records", f"{overview.linked_reaction_records:,}",
                      help=f"Rows linked to a known report; {overview.reactions_per_report:.2f} per "
                           f"report. {overview.unlinked_reaction_records:,} unlinked rows excluded.")
    columns[3].metric("Serious reports", f"{serious.loc['Serious', 'percent']:.1f}%",
                      help="Share of distinct reports classified as Serious")


def render_charts(overview: DashboardOverview) -> None:
    left, right = st.columns(2)
    left.plotly_chart(seriousness_classification_chart(overview.seriousness.classification))
    right.plotly_chart(seriousness_indicator_chart(overview.seriousness.indicators))
    st.caption("Seriousness criteria can overlap, so their shares do not add up to 100%.")


def render_outcomes(outcomes: OutcomeSummary) -> None:
    st.subheader("Patient outcomes")
    left, right = st.columns([3, 2])
    left.plotly_chart(outcome_chart(outcomes.table))
    right.dataframe(outcomes.table, hide_index=True)
    st.caption("\"Unknown\" means the outcome was reported as unknown or conflicts across "
               "duplicate rows; \"Not reported\" means no outcome was recorded. "
               "\"percent_of_known\" compares only reports with a known outcome.")


def render_exports(overview: DashboardOverview, outcomes: OutcomeSummary | None,
                   description: dict) -> None:
    st.subheader("Export results")
    st.caption("Exports contain aggregated results only (no individual reports) and "
               "reflect the filters currently applied.")
    tables = export_tables(overview, outcomes, description)
    st.download_button("Download all results (CSV)", combined_csv_bytes(tables),
                       file_name="canada_vigilance_results.csv", mime="text/csv")
    columns = st.columns(len(tables))
    for column, (name, frame) in zip(columns, tables.items()):
        column.download_button(f"{TABLE_TITLES[name]} (CSV)", to_csv_bytes(frame),
                               file_name=f"{name}.csv", mime="text/csv")


def render_overview(path: Path) -> None:
    selection = sidebar_filters(options_for(str(path)))
    matched, total, overview, outcomes, quality = summarize_selection(str(path), **selection)

    st.caption(DISCLAIMER)
    st.markdown(f"Showing **{matched:,} of {total:,} reports** that match the selected filters.")
    if matched == 0:
        st.warning("No reports match the selected filters. Widen or reset the filters.")
    render_kpis(overview)
    if overview.first_received is not None:
        st.write(f"Initial receipt dates: {overview.first_received:%d %b %Y} to "
                 f"{overview.last_received:%d %b %Y}")
    render_charts(overview)

    if outcomes is not None:
        render_outcomes(outcomes)

    st.subheader("Report association")
    st.dataframe(overview.association, hide_index=True)
    with st.expander("Data quality"):
        st.caption("Source data covers every row in the files. Rows with an invalid or "
                   "unknown report ID can never match a filter, so they are 0 for the "
                   "selected reports. The analytical tables are cleaned before filtering, including removal of exact duplicate rows.")
        st.dataframe(quality, hide_index=True)
    render_exports(overview, outcomes, describe_filters(selection))


@st.cache_resource(show_spinner=False)
def validation_for(path: str):
    raw = load(path)
    return validate_datasets(raw["reports"], raw["report_drugs"], raw["reactions"])


def render_about(path: Path) -> None:
    st.header("About the data")
    st.markdown(
        "Data come from Health Canada's Canada Vigilance program for reports initially "
        "received in 2024-2025. Each report can list several drugs and several reactions, "
        "so report counts use distinct report identifiers. Drug and reaction records count "
        "rows linked to a known report; rows whose report ID is missing or not in the "
        "reports file are excluded and shown under Data quality. Filters keep or drop whole "
        "reports; each page explains its percentage denominator. "
        "Reports with an unknown age or no receipt date are included unless you untick "
        "the matching sidebar option."
    )
    st.info(DISCLAIMER)
    st.subheader("Source key validation")
    validation = validation_for(str(path))
    st.write(f"Reports linked to both a drug and a reaction: "
             f"{validation['reports_with_drugs_and_reactions']:,}")
    if validation["issues"]:
        st.dataframe(validation["issues"], hide_index=True)
    else:
        st.success("No missing, duplicate or orphan key issues detected in source tables.")


st.set_page_config(page_title="Canada Vigilance Analytics", layout="wide")
st.title("Canada Vigilance Adverse Reaction Analytics Tool")
datasets = load_or_stop(DATA_DIR)
page = st.sidebar.radio("Navigation", ["Overview", *analysis_pages(datasets), "About the data"])

if page == "Overview":
    render_overview(DATA_DIR)
elif page == "About the data":
    render_about(DATA_DIR)
else:
    selection = sidebar_filters(options_for(str(DATA_DIR)))
    filtered = selected_data(str(DATA_DIR), **selection)
    st.caption(DISCLAIMER)
    st.markdown(f"Showing **{filtered.matched_reports:,} of {filtered.total_reports:,} reports** "
                "that match the selected filters.")
    if filtered.is_empty:
        st.warning("No reports match the selected filters. Widen or reset the filters.")
    RENDERERS[page](filtered, describe_filters(selection))

