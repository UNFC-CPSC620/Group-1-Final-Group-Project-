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

## Dashboard guide
- **Overview (US04–US06, US11):** report totals, linked record counts, seriousness, outcomes and data quality.
- **Drug involvement (US07):** distinct reports and product labels by suspect/concomitant role. Roles overlap.
- **Adverse reactions (US08):** top MedDRA preferred terms and system organ classes by distinct reports.
- **Reporting trends (US09):** monthly and annual distinct report counts by initial receipt date, excluding undated or conflicting dates.
- **Drug–reaction co-reporting (US10):** select a product and suspect/concomitant/combined involvement. Each reaction's denominator is all selected reports naming that product; co-reporting does not establish causation.
- **About the data:** definitions, limitations and key validation results.

Gender, age and inclusive receipt-date filters apply to every analytical page. The loader preserves identifiers; the cleaner trims text, validates relevant fields and removes exact duplicates. Report IDs link the selected cohort with drugs and reactions. Missing age/date values are included by default where those filters are available. Each page supports aggregate CSV downloads (US12), with the applicable filters and analytical settings. No individual report IDs are exported.

To include the optional original-data regression, set `VIGILANCE_DATA_DIR` to the folder holding the three supplied CSVs before running pytest. These files must stay outside Git. For example:

```bash
VIGILANCE_DATA_DIR=/path/to/data python -m pytest -q
CV_DATA_DIR=/path/to/data python -m streamlit run app.py
```
