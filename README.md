# Canada Vigilance Adverse Reaction Analytics Tool

CPSC 620 — Agile Software Development | Group 1

## Purpose
Explore suspected adverse reaction reporting patterns in Canada during 2024–2025 using Python and Streamlit. Reports do not establish causation, incidence or individual risk.

## Setup
Use Python 3.11 or 3.12. Clone the repository, enter its directory and run:

```bash
python -m venv .venv
```

Activate the environment: Windows PowerShell: `.venv\Scripts\Activate.ps1`; macOS/Linux: `source .venv/bin/activate`.

```bash
python -m pip install -r requirements.txt
```

Place the provided reports.csv, report_drugs.csv and reactions.csv in `data/`. Do not commit the original datasets.

## Run
```bash
python -m streamlit run app.py
```

## Tests
```bash
python -m pytest -q
```
Tests use small synthetic fixtures, so the original CSV files are not needed to run them.

To use data stored somewhere else, set `CV_DATA_DIR` to that folder before launching the app.

## Architecture
- app.py: Streamlit entry point
- src/: data loading, validation, cleaning, analytics and visualizations
- tests/: automated tests using synthetic fixtures
- docs/: planning and development evidence

## Data integrity
REPORT_ID links the three tables. Use distinct report identifiers where appropriate to avoid inflated counts from many-to-many joins. Document missing values, denominators and reporting-date semantics.

## Collaboration
[GitHub Project Page](https://github.com/orgs/UNFC-CPSC620/projects/180/views/2)

Use issue-linked feature branches, peer-reviewed pull requests, and Red–Green–Refactor for selected stories. Close issues only when acceptance criteria and the agreed Definition of Done are met. Team estimates, assignments and Sprint dates require team approval.

## Status
The overview page (US05) shows distinct report totals, record counts, report association and seriousness charts. Sidebar filters (US06) narrow every result by gender, age and initial receipt date. Patient outcomes (US11) are summarized by distinct report, with Unknown and Not reported shown separately. All summaries can be downloaded as CSV (US12), and the exports follow the active filters. Other analyses are added as their stories are merged.
