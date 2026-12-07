"""US10 acceptance criteria: distinct product-report–reaction co-reporting."""

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal


@pytest.fixture
def source_frames():
    drugs = pd.DataFrame([
        ("0007", "Alpha", "Suspect"), ("+7", " alpha ", "Concomitant"),
        ("7.0", "ALPHA", "Suspect"), ("8", "Alpha", "Concomitant"),
        ("9", "Alpha", "Suspect"), ("9007199254740993", "Alpha", "Suspect"),
        ("9007199254740992", "Beta", "Suspect"), ("10", "Alpha", "Other"),
        ("0", "Alpha", "Suspect"), (None, "Alpha", "Suspect"), ("11", " ", "Suspect"),
    ], columns=["REPORT_ID", "DRUGNAME", "DRUGINVOLV_ENG"])
    reactions = pd.DataFrame([
        ("7", "Headache"), ("7.0", "Headache"), ("+7", "Nausea"),
        ("8", " Nausea "), ("8", "Headache"), ("9", None),
        ("9007199254740993", "Dizziness"), ("9007199254740992", "Headache"),
        ("10", "Headache"), ("0", "Headache"), (None, "Headache"),
    ], columns=["REPORT_ID", "PT_NAME_ENG"])
    return drugs, reactions


def summarize(frames, product="Alpha", **kwargs):
    from src.co_reporting import summarize_co_reporting

    return summarize_co_reporting(*frames, product=product, **kwargs)


def test_distinct_report_counts_and_denominator(source_frames):
    result = summarize(source_frames)
    assert result.total_product_reports == 4
    assert result.reports_with_ranked_reactions == 3
    assert result.ranking["preferred_term"].tolist() == ["Headache", "Nausea", "Dizziness"]
    assert result.ranking["report_count"].tolist() == [2, 2, 1]
    assert result.ranking["percent"].tolist() == [50.0, 50.0, 25.0]
    assert result.ranking["denominator"].tolist() == [4, 4, 4]
    assert result.ranking["rank"].tolist() == [1, 2, 3]


@pytest.mark.parametrize("role,total,counts", [
    ("suspect", 3, [1, 1, 1]), ("concomitant", 2, [2, 2]), ("combined", 4, [2, 2, 1])
])
def test_role_and_product_filters(source_frames, role, total, counts):
    result = summarize(source_frames, product="  aLPHA ", involvement=role)
    assert result.total_product_reports == total
    assert result.ranking["report_count"].tolist() == counts


def test_cohort_restricts_drug_and_reaction_records(source_frames):
    result = summarize(source_frames, report_ids=["+7", "0008", "10", "0"])
    assert result.total_product_reports == 2
    assert result.ranking["preferred_term"].tolist() == ["Headache", "Nausea"]
    assert result.ranking["report_count"].tolist() == [2, 2]
    assert result.ranking["percent"].tolist() == [100.0, 100.0]


def test_large_adjacent_ids_do_not_collide(source_frames):
    result = summarize(source_frames, product="Beta")
    assert result.total_product_reports == 1
    assert result.ranking["preferred_term"].tolist() == ["Headache"]
    assert result.ranking["report_count"].tolist() == [1]


def test_top_n_keeps_full_denominator(source_frames):
    result = summarize(source_frames, top_n=1)
    assert result.ranking["preferred_term"].tolist() == ["Headache"]
    assert result.ranking["denominator"].tolist() == [4]
    assert result.total_product_reports == 4
    assert result.reports_with_ranked_reactions == 3


@pytest.mark.parametrize("product", [None, "", "No matching product"])
def test_empty_product_selection(source_frames, product):
    result = summarize(source_frames, product=product)
    assert result.total_product_reports == 0
    assert result.reports_with_ranked_reactions == 0
    assert result.ranking.empty
    assert list(result.ranking.columns) == ["rank", "preferred_term", "report_count", "percent", "denominator"]


def test_empty_cohort_and_empty_inputs(source_frames):
    assert summarize(source_frames, report_ids=[]).ranking.empty
    assert summarize(tuple(frame.iloc[:0] for frame in source_frames)).ranking.empty


def test_product_with_no_named_reactions_keeps_denominator(source_frames):
    result = summarize(source_frames, report_ids=["9"])
    assert result.total_product_reports == 1
    assert result.reports_with_ranked_reactions == 0
    assert result.ranking.empty


def test_products_are_distinct_valid_and_filter_aware(source_frames):
    from src.co_reporting import available_products

    drugs, _ = source_frames
    assert [x.casefold() for x in available_products(drugs)] == ["alpha", "beta"]
    assert [x.casefold() for x in available_products(drugs, involvement="concomitant")] == ["alpha"]
    assert available_products(drugs, report_ids=["0", "10", "11"]) == []


@pytest.mark.parametrize("top_n", [0, -1, True, 1.2, "2"])
def test_invalid_top_n(source_frames, top_n):
    with pytest.raises(ValueError, match="top_n"):
        summarize(source_frames, top_n=top_n)


def test_invalid_role_and_missing_columns(source_frames):
    with pytest.raises(ValueError, match="involvement"):
        summarize(source_frames, involvement="other")
    drugs, reactions = source_frames
    with pytest.raises(ValueError, match="DRUGNAME"):
        summarize((drugs.drop(columns="DRUGNAME"), reactions))
    with pytest.raises(ValueError, match="PT_NAME_ENG"):
        summarize((drugs, reactions.drop(columns="PT_NAME_ENG")))


def test_input_frames_unchanged(source_frames):
    original = [frame.copy(deep=True) for frame in source_frames]
    summarize(source_frames)
    for before, after in zip(original, source_frames):
        assert_frame_equal(before, after)
