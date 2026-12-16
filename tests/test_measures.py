import json
import subprocess
import sys

import pytest

from temporal_rank import analyze, from_group


def observations(data):
    return [
        dict(group="example", year=year, variant=name, frequency=value)
        for year, values in data.items() for name, value in zip("ABC", values, strict=True)
    ]


def get(data, **kwargs):
    report = analyze(observations(data), endpoint=max(data), **kwargs)
    return report["groups"][0]["measures"]


def test_exact_fitness_and_full_open_list_contrasts():
    measures = get({2000: ("1", ".5", ".25"), 2001: (".25", "1", ".5"),
                    2002: (".5", "1", ".25")}, top_k=2)
    fit = measures["fitness"][0]
    assert fit["items"] == [
        dict(variant="A", fitness="1", exact_ratio=dict(score="1", top_score="1")),
        dict(variant="B", fitness="0.5", exact_ratio=dict(score="0.5", top_score="1"))]
    assert [(row["fitness"], row["P"], row["P_over_Pmax"]) for row in fit["pmf"]] == [
        ("0.5", .5, 1), ("1", .5, 1)]
    assert measures["rank_trajectories"][0] == dict(variant="A", year=2000, rank=1, R_N0=.5)

    flux = measures["flux"]
    assert (flux["mean"], flux["exits"], flux["denominator"]) == (.5, 2, 4)
    assert [(row["F_minus"], row["F_plus"]) for row in flux["by_rank"]] == [(.5, 0), (.5, 1)]
    assert [row["C_R"] for row in measures["change"]] == [.5, 1]
    assert [row["o_t"] for row in measures["turnover"]["by_time"]] == [1, 1.5, 1.5]
    assert (measures["turnover"]["distinct"], measures["turnover"]["mean_rate"]) == (3, .25)
    ranks = measures["diversity"]["by_rank"]
    assert [row["distinct"] for row in ranks] == [2, 3]
    assert [row["si_written"]["distinct_excluding_t0"] for row in ranks] == [1, 2]
    top = measures["success_surprise"][0]["rows"]["top"]
    bottom = measures["success_surprise"][0]["rows"]["bottom"]
    assert top["counts"] == dict(top=1, bottom=0, outside=1)
    assert bottom["counts"] == dict(top=1, bottom=0, outside=1)
    assert top["probabilities"] == dict(top=.5, bottom=0, outside=.5)
    assert measures["inertia"][0]["value"] == .5
    author = measures["success_surprise"][0]["farranks_zero_based_inclusive"]
    assert author["top_size"] == 2 and author["rows"]["bottom"]["denominator"] == 0
    assert set(author["rows"]["bottom"]["probabilities"].values()) == {None}
    rows = measures["displacement"]["by_rank"]
    assert all(sum(cell["count"] for cell in r["destinations"]) == r["denominator"] == 2 for r in rows)
    assert rows[0]["destinations"] == [
        dict(rank=1, count=1, probability=.5), dict(rank="outside", count=1, probability=.5)]


def test_original_grid_fixed_origin_and_gap_safe_lags():
    data = {2000: ("1", ".4", ".3"), 2001: (".3", "1", ".4"), 2002: (".3", "1", ".4"),
            2003: (None, "1", ".4"), 2004: ("1", ".4", ".3"), 2005: ("1", ".4", ".3"),
            2006: ("1", ".4", ".3")}
    m = get(data, stride=2, lags=[1, 2], top_k=2)
    assert m["sampling"]["sampled_years"] == [2000, 2002, 2004, 2006]
    assert m["sampling"]["adjacent_support"] == dict(
        possible_windows=3, endpoint_supported_windows=3, gap_free_windows=2, excluded_gap_windows=1)
    assert m["flux"]["mean"] == .25
    assert (m["inertia"][0]["lag_years"], m["inertia"][0]["value"]) == (2, .5)
    assert m["inertia"][1]["lag_years"] == 4 and m["inertia"][1]["value"] is None
    assert m["inertia"][1]["support"]["endpoint_supported_windows"] == 2
    assert m["turnover"]["mean_rate"] == .25
    assert m["turnover"]["stretches"] == [
        dict(first_year=2000, last_year=2002, new_members=1, transitions=1, denominator=2, rate=.5),
        dict(first_year=2004, last_year=2006, new_members=0, transitions=1, denominator=2, rate=0),
    ]


def test_odd_split_single_position_and_unknown_sampled_origin():
    data = {2000: (None, "1", ".4"), 2001: (".2", "1", ".4"), 2002: ("1", ".4", ".2")}
    measures = get(data)
    matrix = measures["success_surprise"][0]
    assert matrix["top_size"] == 1 and matrix["effective_c"] == 1/3
    assert matrix["farranks_zero_based_inclusive"]["top_size"] == 2
    assert measures["fitness"][0]["pmf"] is None
    two = get(data, stride=2, top_k=1)
    assert two["sampling"]["sampled_years"] == [2000, 2002]
    assert two["success_surprise"][0]["status"] == "no_two_regions"
    assert two["inertia"][0]["value"] is None
    assert two["flux"]["mean"] is None
    assert two["turnover"]["mean_rate"] is None
    assert two["diversity"]["by_rank"][0]["si_written"]["d_R"] == .5


@pytest.mark.parametrize("options", [
    {"c": 1}, {"c": "nan"}, {"c": True}, {"lags": []}, {"lags": [1, 1]},
    {"lags": [True]}, {"lags": 2}, {"stride": 0}, {"stride": True},
])
def test_invalid_measure_options(options):
    with pytest.raises(ValueError):
        get({2000: ("1", ".5", ".25")}, **options)


def test_disagreement_with_parent_transition_is_rejected():
    report = analyze(observations({2000: ("1", ".5", ".25"), 2001: (".25", "1", ".5")}),
                     endpoint=2001, top_k=2)
    group, = report["groups"]
    group["transitions"][0]["exits"] = []
    with pytest.raises(ValueError, match="disagree"):
        from_group(group)


def test_cli_subsampling_without_site_packages(tmp_path, isolated_rank_env):
    source = tmp_path/"data.csv"
    source.write_text("group,year,variant,frequency\ng,2000,a,.1\ng,2000,b,.2\n"
                      "g,2001,a,.3\ng,2001,b,.2\ng,2002,a,.3\ng,2002,b,.2\n")
    result = subprocess.run(
        [sys.executable, "-B", "-S", "-m", "temporal_rank", str(source), "--endpoint", "2002",
         "--lags", "1", "2", "--stride", "2", "--c", ".6"],
        capture_output=True, text=True, check=True, env=isolated_rank_env, cwd=tmp_path)
    measures = json.loads(result.stdout)["groups"][0]["measures"]
    assert measures["flux"]["mean"] == 0
    assert measures["inertia"][0]["value"] == 0
    assert measures["inertia"][1]["value"] is None
