import os
from pathlib import Path

import streamlit as st

from src.dashboard_overview import build_overview
from src.data_loader import load_datasets
from src.visualizations import seriousness_classification_chart, seriousness_indicator_chart

DISCLAIMER = (
    "Suspected adverse reaction reports do not establish causation, incidence "
    "or individual risk. Counts reflect reporting activity only."
)

st.set_page_config(page_title="Canada Vigilance Analytics", layout="wide")
st.title("Canada Vigilance Adverse Reaction Analytics Tool")

data_dir = Path(os.environ.get("CV_DATA_DIR", Path(__file__).parent / "data"))


@st.cache_data(show_spinner="Loading Canada Vigilance data...")
def load(path):
    return load_datasets(Path(path))


page = st.sidebar.radio("Navigation", ["Overview", "About the data"])

try:
    datasets = load(str(data_dir))
except FileNotFoundError as error:
    st.error(f"Data files not found in {data_dir}. Place reports.csv, report_drugs.csv "
             f"and reactions.csv in the data folder. ({error})")
    st.stop()
except ValueError as error:
    st.error(f"The data files could not be validated: {error}")
    st.stop()

if page == "Overview":
    overview = build_overview(datasets["reports"], datasets["report_drugs"], datasets["reactions"])
    st.caption(DISCLAIMER)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Distinct reports", f"{overview.total_reports:,}")
    c2.metric("Drug records", f"{overview.drug_records:,}")
    c3.metric("Reaction records", f"{overview.reaction_records:,}")
    serious = overview.seriousness.classification.set_index("seriousness")
    c4.metric("Serious reports", f"{serious.loc['Serious', 'percent']:.1f}%")

    if overview.first_received is not None:
        st.write(f"Initial receipt dates: {overview.first_received:%d %b %Y} to "
                 f"{overview.last_received:%d %b %Y}")

    left, right = st.columns(2)
    left.plotly_chart(seriousness_classification_chart(overview.seriousness.classification))
    right.plotly_chart(seriousness_indicator_chart(overview.seriousness.indicators))

    st.subheader("Report association")
    st.dataframe(overview.association, hide_index=True)
else:
    st.header("About the data")
    st.markdown(
        "Data come from Health Canada's Canada Vigilance program for reports initially "
        "received in 2024-2025. Each report can list several drugs and several reactions, "
        "so all counts here use distinct report identifiers."
    )
    st.info(DISCLAIMER)
