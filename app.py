"""Streamlit entry point: python -m streamlit run app.py"""

import os
from pathlib import Path

import streamlit as st

from src.dashboard_overview import DashboardOverview, build_overview
from src.data_loader import load_datasets
from src.report_filters import ReportFilter, apply_filters, filter_options
from src.visualizations import seriousness_classification_chart, seriousness_indicator_chart

DISCLAIMER = (
    "Suspected adverse reaction reports do not establish causation, incidence "
    "or individual risk. Counts reflect reporting activity only."
)
PAGES = ("Overview", "About the data")
# CV_DATA_DIR lets tests (and teammates) point the app at another folder.
DATA_DIR = Path(os.environ.get("CV_DATA_DIR", Path(__file__).parent / "data"))


@st.cache_data(show_spinner="Loading Canada Vigilance data...")
def load(path: str):
    return load_datasets(Path(path))


def load_or_stop(path: Path):
    """Load the CSVs or show actionable guidance and stop this run."""
    try:
        return load(str(path))
    except FileNotFoundError as error:
        st.error(f"Data files not found in {path}. Place reports.csv, report_drugs.csv "
                 f"and reactions.csv in the data folder. ({error})")
    except ValueError as error:
        st.error(f"The data files could not be validated: {error}")
    st.stop()


def render_kpis(overview: DashboardOverview) -> None:
    serious = overview.seriousness.classification.set_index("seriousness")
    columns = st.columns(4)
    columns[0].metric("Distinct reports", f"{overview.total_reports:,}")
    columns[1].metric("Drug records", f"{overview.drug_records:,}",
                      help=f"{overview.drugs_per_report:.2f} per report")
    columns[2].metric("Reaction records", f"{overview.reaction_records:,}",
                      help=f"{overview.reactions_per_report:.2f} per report")
    columns[3].metric("Serious reports", f"{serious.loc['Serious', 'percent']:.1f}%",
                      help="Share of distinct reports classified as Serious")


def sidebar_filters(reports):
    options = filter_options(reports)
    st.sidebar.header("Filters")
    genders = None
    if options.genders is not None:
        genders = st.sidebar.multiselect("Gender", options.genders, default=options.genders,
                                         key="gender_filter")
    age_range = None
    include_unknown_age = True
    if options.min_age is not None:
        low = int(options.min_age)
        high = int(options.max_age) + (0 if options.max_age == int(options.max_age) else 1)
        age_range = st.sidebar.slider("Age (years)", low, high, (low, high), key="age_filter")
        include_unknown_age = st.sidebar.checkbox("Include reports with unknown age", True,
                                                  key="unknown_age_filter")
    date_range = None
    if options.first_date is not None:
        first = options.first_date.date()
        last = options.last_date.date()
        picked = st.sidebar.date_input("Initial receipt date", (first, last), first, last,
                                       key="date_filter")
        if len(picked) == 2:
            date_range = picked
    return ReportFilter(genders=genders, age_range=age_range,
                        include_unknown_age=include_unknown_age, date_range=date_range)


def render_overview(datasets) -> None:
    criteria = sidebar_filters(datasets["reports"])
    filtered = apply_filters(datasets["reports"], datasets["report_drugs"],
                             datasets["reactions"], criteria)
    overview = build_overview(filtered.reports, filtered.report_drugs, filtered.reactions)
    st.caption(DISCLAIMER)
    st.markdown(f"Showing **{filtered.matched_reports:,} of {filtered.total_reports:,} reports** "
                "that match the selected filters.")
    if filtered.is_empty:
        st.warning("No reports match the selected filters. Widen or reset the filters.")
    render_kpis(overview)
    if overview.first_received is not None:
        st.write(f"Initial receipt dates: {overview.first_received:%d %b %Y} to "
                 f"{overview.last_received:%d %b %Y}")

    left, right = st.columns(2)
    left.plotly_chart(seriousness_classification_chart(overview.seriousness.classification))
    right.plotly_chart(seriousness_indicator_chart(overview.seriousness.indicators))
    st.caption("Seriousness criteria can overlap, so their shares do not add up to 100%.")

    st.subheader("Report association")
    st.dataframe(overview.association, hide_index=True)
    with st.expander("Data quality"):
        st.write(f"Rows with invalid report IDs: {overview.seriousness.invalid_id_rows:,}")
        st.write(f"Duplicate report ID rows: {overview.seriousness.duplicate_id_rows:,}")


def render_about() -> None:
    st.header("About the data")
    st.markdown(
        "Data come from Health Canada's Canada Vigilance program for reports initially "
        "received in 2024-2025. Each report can list several drugs and several reactions, "
        "so all counts here use distinct report identifiers."
    )
    st.info(DISCLAIMER)


st.set_page_config(page_title="Canada Vigilance Analytics", layout="wide")
st.title("Canada Vigilance Adverse Reaction Analytics Tool")
page = st.sidebar.radio("Navigation", PAGES)
datasets = load_or_stop(DATA_DIR)

if page == "Overview":
    render_overview(datasets)
else:
    render_about()
