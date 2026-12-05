"""US06 acceptance tests: demographic and date filters with report-level denominators."""

import pandas as pd
import pytest

from dashboard_fixtures import drugs_frame, reactions_frame, reports_frame


def filters():
    # Imported lazily so the RED run reports every specification separately.
    from src import report_filters

    return report_filters


@pytest.fixture
def datasets():
    reports = reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 34, "DATINTRECEIVED": "05-JAN-24",
         "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious"},
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": 70, "DATINTRECEIVED": "14-MAR-24",
         "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious"},
        {"REPORT_ID": 3, "GENDER_ENG": "Female", "AGE_Y": 18, "DATINTRECEIVED": "30-JUN-25",
         "SERIOUSNESS_CODE": "02", "SERIOUSNESS_ENG": "Not Serious"},
        {"REPORT_ID": 4, "GENDER_ENG": " ", "AGE_Y": None, "DATINTRECEIVED": "31-DEC-25"},
        {"REPORT_ID": 5, "GENDER_ENG": "Male", "AGE_Y": 65, "DATINTRECEIVED": None,
         "SERIOUSNESS_CODE": "01", "SERIOUSNESS_ENG": "Serious"},
    )
    report_drugs = drugs_frame((10, 1), (11, 1), (12, 2), (13, 3), (14, "0005"))
    reactions = reactions_frame((20, 1), (21, 3), (22, 4), (23, 5), (24, 5))
    return reports, report_drugs, reactions


def apply(datasets, **criteria):
    module = filters()
    return module.apply_filters(*datasets, module.ReportFilter(**criteria))


def ids(frame):
    return sorted(int(value) for value in frame["REPORT_ID"])


def test_options_describe_available_filter_values(datasets):
    options = filters().filter_options(datasets[0])

    assert options.genders == ["Female", "Male", "Unknown"]
    assert (options.min_age, options.max_age) == (18, 70)
    assert options.first_date == pd.Timestamp("2024-01-05")
    assert options.last_date == pd.Timestamp("2025-12-31")


def test_no_criteria_keeps_every_report(datasets):
    result = apply(datasets)

    assert result.matched_reports == result.total_reports == 5
    assert len(result.report_drugs) == 5
    assert len(result.reactions) == 5


def test_gender_filter_keeps_only_selected_reports_and_their_records(datasets):
    result = apply(datasets, genders=["Male"])

    assert ids(result.reports) == [2, 5]
    assert ids(result.report_drugs) == [2, 5]
    assert ids(result.reactions) == [5, 5]


def test_missing_gender_is_selectable_as_unknown(datasets):
    result = apply(datasets, genders=["Unknown"])

    assert ids(result.reports) == [4]


def test_age_range_is_inclusive(datasets):
    result = apply(datasets, age_range=(18, 65))

    assert ids(result.reports) == [1, 3, 4, 5]


def test_unknown_age_can_be_excluded(datasets):
    result = apply(datasets, age_range=(18, 65), include_unknown_age=False)

    assert ids(result.reports) == [1, 3, 5]


def test_date_range_is_inclusive_and_drops_undated_reports_when_asked(datasets):
    result = apply(datasets, date_range=("2024-01-05", "2024-03-14"), include_undated=False)

    assert ids(result.reports) == [1, 2]


def test_undated_reports_are_kept_by_default_with_a_date_range(datasets):
    # Review on #59: the default full date range must not silently drop undated reports.
    result = apply(datasets, date_range=("2024-01-05", "2024-03-14"))

    assert ids(result.reports) == [1, 2, 5]


def test_filters_combine_with_and_logic(datasets):
    result = apply(datasets, genders=["Female"], age_range=(30, 100),
                   date_range=("2024-01-01", "2025-12-31"), include_undated=False)

    assert ids(result.reports) == [1]


def test_overview_denominators_follow_the_filtered_reports(datasets):
    from src.dashboard_overview import build_overview

    result = apply(datasets, genders=["Male"])
    overview = build_overview(result.reports, result.report_drugs, result.reactions)
    serious = overview.seriousness.classification.set_index("seriousness")

    assert overview.total_reports == overview.seriousness.total_reports == 2
    assert serious.loc["Serious", "count"] == 1
    assert serious.loc["Serious", "percent"] == 50
    assert overview.association["reports"].sum() == 2


def test_empty_selection_returns_empty_tables_without_errors(datasets):
    from src.dashboard_overview import build_overview

    result = apply(datasets, genders=[])

    assert result.is_empty
    assert result.matched_reports == 0
    assert list(result.reports.columns) == list(datasets[0].columns)
    overview = build_overview(result.reports, result.report_drugs, result.reactions)
    assert overview.total_reports == 0


def test_criteria_that_match_nothing_are_reported_as_empty(datasets):
    result = apply(datasets, age_range=(90, 100), include_unknown_age=False)

    assert result.is_empty
    assert len(result.reactions) == 0


@pytest.mark.parametrize("criteria", [
    {"age_range": (70, 18)},
    {"date_range": ("2025-01-01", "2024-01-01")},
])
def test_reversed_ranges_are_rejected(datasets, criteria):
    with pytest.raises(ValueError, match="range"):
        apply(datasets, **criteria)


def test_filtering_on_a_missing_column_is_rejected(datasets):
    reports, report_drugs, reactions = datasets

    with pytest.raises(ValueError, match="GENDER_ENG"):
        filters().apply_filters(reports.drop(columns="GENDER_ENG"), report_drugs, reactions,
                                filters().ReportFilter(genders=["Female"]))


def test_inputs_are_not_modified(datasets):
    copies = [frame.copy(deep=True) for frame in datasets]
    apply(datasets, genders=["Female"], age_range=(0, 40))

    for original, copy in zip(datasets, copies):
        pd.testing.assert_frame_equal(original, copy)


def test_options_count_undated_and_unknown_age_reports(datasets):
    options = filters().filter_options(datasets[0])

    assert options.undated_reports == 1
    assert options.unknown_age_reports == 1


@pytest.mark.parametrize("bad_age", [-5, float("inf"), float("-inf"), "abc"])
def test_invalid_ages_do_not_set_slider_bounds_and_count_as_unknown(datasets, bad_age):
    reports, report_drugs, reactions = datasets
    reports = reports.astype({"AGE_Y": object})
    reports.loc[reports["REPORT_ID"] == 3, "AGE_Y"] = bad_age

    options = filters().filter_options(reports)
    known_only = filters().apply_filters(
        reports, report_drugs, reactions,
        filters().ReportFilter(age_range=(0, 120), include_unknown_age=False))

    assert (options.min_age, options.max_age) == (34, 70)
    assert options.unknown_age_reports == 2
    assert ids(known_only.reports) == [1, 2, 5]


def test_a_single_known_age_gives_equal_bounds(datasets):
    single = reports_frame({"REPORT_ID": 1, "AGE_Y": 40})

    options = filters().filter_options(single)

    assert (options.min_age, options.max_age) == (40, 40)


def test_selected_report_ids_include_reports_without_reactions(datasets):
    # US08 contract: the reaction denominator is every selected report, with or without reactions.
    result = apply(datasets, genders=["Male"])

    assert sorted(result.report_ids) == ["2", "5"]
    assert ids(result.reactions) == [5, 5]


def test_selected_period_feeds_reporting_trends(datasets):
    # US09 contract: trends use the selected reports and the explicit selected period.
    from src.reporting_trends import summarize_reporting_trends

    result = apply(datasets, date_range=("2024-01-01", "2024-12-31"))
    start, end = result.period
    trends = summarize_reporting_trends(result.reports, start_date=start, end_date=end)

    assert result.period == (pd.Timestamp("2024-01-01"), pd.Timestamp("2024-12-31"))
    assert trends.selected_reports == 2
    assert trends.undated_reports == 1
    assert len(trends.monthly) == 12
    assert apply(datasets).period is None


def test_quality_table_separates_source_and_selected_counts():
    reports = reports_frame(
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 30, "DATINTRECEIVED": "05-JAN-24"},
        {"REPORT_ID": 1, "GENDER_ENG": "Female", "AGE_Y": 30, "DATINTRECEIVED": "05-JAN-24"},
        {"REPORT_ID": 2, "GENDER_ENG": "Male", "AGE_Y": None, "DATINTRECEIVED": None},
        {"REPORT_ID": None, "GENDER_ENG": "Male", "AGE_Y": 50, "DATINTRECEIVED": "05-JAN-24"},
    )
    data = (reports, drugs_frame((10, 1), (11, 999)), reactions_frame((20, 2), (21, None)))
    module = filters()
    selected = module.apply_filters(*data, module.ReportFilter(genders=["Female"]))

    table = module.quality_table(*data, selected).set_index("Measure")

    assert list(table.columns) == ["Source data", "Selected reports"]
    assert table.loc["Rows with invalid report IDs"].tolist() == [1, 0]
    assert table.loc["Duplicate report ID rows"].tolist() == [1, 1]
    assert table.loc["Drug rows not linked to a known report"].tolist() == [1, 0]
    assert table.loc["Reaction rows not linked to a known report"].tolist() == [1, 0]
    assert table.loc["Reports with unknown age"].tolist() == [1, 0]
    assert table.loc["Reports without a receipt date"].tolist() == [1, 0]
