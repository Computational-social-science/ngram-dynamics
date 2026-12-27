import pytest

from temporal_rank.api import analyze, turning_years
from temporal_rank.inputs import parse_roster
from temporal_rank import diagnostics


def rows(group, start, values):
    return [
        dict(group=group, year=year, variant=variant, frequency=value)
        for year, annual in enumerate(values, start)
        for variant, value in annual.items()
    ]


def test_fixed_roster_keeps_never_observed_cells_and_legacy_rank():
    records = rows("sample", 2001, [{"A": ".2", "B": ".1"}, {"A": ".1", "B": ".2"}])
    legacy = analyze(records, start_year=2001, endpoint=2002, top_k=1)
    fixed = analyze(records, start_year=2001, endpoint=2002, top_k=1,
                    roster={"sample": ["A", "B", "C"], "absent": ["X", "Y"]})
    absent, group = fixed["groups"]
    assert absent["complete_years"] == 0 and absent["variants"] == ["X", "Y"]
    assert group["variants"] == ["A", "B", "C"]
    assert [year["missing_variants"] for year in group["years"]] == [["C"], ["C"]]
    assert group["position_changes"][0]["comparable_transitions"] == 0
    assert legacy["groups"][0]["position_changes"][0]["changes"] == 1
    assert legacy["groups"][0]["comparability"] == {"status": "unknown", "basis": "scores_only"}
    pair, = [pair for pair in fixed["pairs"] if (pair["first"], pair["second"]) == ("A", "B")]
    assert pair["switches"] == 1


@pytest.mark.parametrize("roster", [{}, {"sample": ["A"]}, {"sample": ["A", "A"]},
                                    {"sample": "AB"}, {"": ["A", "B"]}])
def test_invalid_declared_rosters(roster):
    with pytest.raises(ValueError, match="roster"):
        analyze(rows("sample", 2001, [{"A": ".1"}]), endpoint=2001, roster=roster)


def test_roster_rejects_undeclared_rows_even_outside_window():
    records = rows("sample", 2000, [{"C": ".1"}, {"A": ".2", "B": ".1"}])
    with pytest.raises(ValueError, match="Undeclared"):
        analyze(records, start_year=2001, endpoint=2001, roster={"sample": ["A", "B"]})


def test_turning_years_observes_declared_missing_form():
    result = turning_years(rows("sample", 2001, [{"A": ".2"}]), start_year=2001, endpoint=2002,
                           roster={"sample": ["A", "B"]})
    group, = result["groups"]
    assert group["terms"] == ["A", "B"]
    assert all(not summary["takeover_years"] for summary in group["directions"].values())


def test_nfc_collision_never_merges_or_relabels_distinct_values():
    composed, decomposed = "caf\u00e9", "cafe\u0301"
    records = rows("sample", 2000, [{composed: ".2", decomposed: ".1"}])
    with pytest.raises(ValueError, match="NFC collision"):
        analyze(records, endpoint=2000)
    with pytest.raises(ValueError, match="NFC collision"):
        analyze(records[:1], endpoint=2000, roster={"sample": [composed, decomposed]})
    group, = analyze(records, endpoint=2000, normalization="none")["groups"]
    assert set(group["variants"]) == {composed, decomposed}
    exact = rows("sample", 2000, [{decomposed: ".2", "CAFE": ".1", "cafe": ".05"}])
    group, = analyze(exact, endpoint=2000)["groups"]
    assert set(group["variants"]) == {decomposed, "CAFE", "cafe"}
    with pytest.raises(ValueError, match="normalization"):
        analyze(records, endpoint=2000, normalization="casefold")


def test_common_support_intersects_real_edges_and_abstains():
    values = [{"a": ".2", "b": ".1"}, {"a": ".1", "b": ".2"}]
    report = analyze(rows("first", 2000, values) + rows("second", 2002, values), endpoint=2003)
    result = diagnostics.common_support(report)
    assert result["calendar"] == [2000, 2003]
    assert result["edges"] == []
    assert [group["available_edges"] for group in result["groups"]] == [[[2000, 2001]], [[2002, 2003]]]
    assert [(group["changes"], group["comparable_annual_transitions"]) for group in result["groups"]] == [
        (None, 0), (None, 0)]


def test_leader_scope_requires_evidence_and_does_not_bridge_top_ties():
    group_one = [{"a": ".3", "b": ".1", "c": ".1"}, {"a": ".1", "b": ".3", "c": ".1"},
                 {"a": ".2", "b": ".2", "c": ".1"}, {"a": ".3", "b": ".1", "c": ".05"},
                 {"a": ".3", "b": ".1", "c": ".05"}]
    group_two = [{"x": ".3", "y": ".1"}] * 5
    records = rows("one", 2000, group_one) + rows("two", 2000, group_two)
    with pytest.raises(ValueError, match="rank_evidence"):
        diagnostics.common_support(analyze(records, endpoint=2004), scope="leader")
    report = analyze(records, endpoint=2004, rank_evidence=True, stride=2)
    full = diagnostics.common_support(report)
    assert full["edges"] == [[2003, 2004]]
    result = diagnostics.common_support(report, scope="leader")
    assert result["edges"] == [[2000, 2001], [2003, 2004]]
    assert [group["changes"] for group in result["groups"]] == [1, 0]



def test_relation_report_preserves_candidate_identity_and_all_missing_calendar():
    roster = {"sample": {"variants": ["first", "second"], "relation": "lexical_alternative"}}
    assert parse_roster(roster) == ({"sample": ["first", "second"]}, {"sample": "lexical_alternative"})
    report = analyze([], start_year=2001, endpoint=2002, roster=roster)
    group, = report["groups"]
    assert group["relation"] == "lexical_alternative" and group["complete_years"] == 0
    assert turning_years([], start_year=2001, endpoint=2002, roster=roster)["groups"][0]["relation"] == group["relation"]


@pytest.mark.parametrize("details", [{"variants": ["A", "B"]}, {"variants": ["A", "B"], "relation": " "},
                                    {"variants": ["A", "B"], "relation": "x", "extra": "x"},
                                    {"variants": ["A", "B"], "relation": "spelling\x00"}])
def test_invalid_relation_records(details):
    with pytest.raises(ValueError, match="[Rr]oster"):
        parse_roster({"sample": details})



def test_common_support_keeps_independent_windows_and_counts_only_shared_edges():
    first = analyze(rows("first", 2000, [{"a": ".3", "b": ".1"}, {"a": ".1", "b": ".3"},
                                        {"a": ".3", "b": ".1"}]), endpoint=2002)
    second = analyze(rows("second", 2001, [{"x": ".3", "y": ".1"}] * 3), endpoint=2003)
    result = diagnostics.common_support(first, second)
    assert result["calendar"] == [2001, 2002]
    assert result["edges"] == [[2001, 2002]]
    assert [group["available_edges"] for group in result["groups"]] == [
        [[2000, 2001], [2001, 2002]], [[2001, 2002], [2002, 2003]]]
    assert [group["changes"] for group in result["groups"]] == [1, 0]


def test_independent_reports_can_lack_calendar_or_edge_overlap():
    values = [{"a": ".2", "b": ".1"}] * 2
    first = analyze(rows("first", 2000, values), endpoint=2002)
    second = analyze(rows("second", 2002, values), start_year=2001, endpoint=2003)
    disjoint = analyze(rows("third", 2005, values), endpoint=2006)
    for other, calendar in [(second, [2001, 2002]), (disjoint, None)]:
        result = diagnostics.common_support(first, other)
        assert result["calendar"] == calendar and result["edges"] == []
        assert [group["changes"] for group in result["groups"]] == [None, None]


def test_independent_leader_scope_resolves_lower_ties():
    values = [{"a": ".3", "b": ".1", "c": ".1"}, {"a": ".1", "b": ".3", "c": ".1"}]
    first = analyze(rows("first", 2000, values), endpoint=2001, rank_evidence=True)
    second = analyze(rows("second", 2000, [{"x": ".3", "y": ".1"}] * 2), endpoint=2001,
                     rank_evidence=True)
    assert diagnostics.common_support(first, second)["edges"] == []
    leader = diagnostics.common_support(first, second, scope="leader")
    assert leader["edges"] == [[2000, 2001]]
    assert [group["changes"] for group in leader["groups"]] == [1, 0]
    with pytest.raises(ValueError, match="Duplicate group"):
        diagnostics.common_support(first, first)


def test_independent_reports_reject_implicit_raw_identity_mixture():
    values = [{"a": ".3", "b": ".1"}] * 2
    first = analyze(rows("first", 2000, values), endpoint=2001, normalization="none")
    first["viewer_source"] = {"profile": {"normalization": "none"}}
    second = analyze(rows("second", 2000, values), endpoint=2001)
    for mode in (None, "NFC"):
        if mode is not None:
            second["normalization"] = mode
        with pytest.raises(ValueError, match="normalization"):
            diagnostics.common_support(first, second)
    second["normalization"] = "none"
    assert diagnostics.common_support(first, second)["edges"] == [[2000, 2001]]
