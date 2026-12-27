"""Independent small-sample controls for simultaneous multinomial rank inference."""

from itertools import product
import json
from math import comb

import pytest

from ngram_dynamics import rank_confidence
from ngram_dynamics.audit import main
from temporal_rank.inference import _events, _holm


def records(*panels):
    return [dict(year=y, variant=v, count=k) for y, values in enumerate(panels, 2000)
            for v, k in zip("ABC", values)]


def infer(*panels, alpha=.05):
    return rank_confidence(records(*panels), sampling="iid_multinomial", alpha=alpha)


def test_exact_tail_and_family_size():
    r = infer((10, 0, 0), (5, 5, 0))
    assert r["hypotheses"] == 12
    t = r["years"][0]["tests"][0]
    assert t["p_value"] == pytest.approx(1/1024, abs=1e-15)
    assert t["adjusted_p"] == pytest.approx(12/1024, abs=1e-15)
    assert r["years"][0]["rank_sets"] == {"A": [1, 1], "B": [2, 3], "C": [2, 3]}
    assert r["years"][1]["status"] == "unresolved"
    assert r["transitions"][0]["status"] == "unresolved"


def test_holm_step_down_monotone():
    tests = [dict(p_value=p) for p in (.016, .012, .011, .8)]
    _holm(tests, .05)
    assert [t["adjusted_p"] for t in tests] == pytest.approx([.044, .044, .044, .8])
    assert [t["rejected"] for t in tests] == [True, True, True, False]


def test_joint_first_change_set_and_gap_boundaries():
    r = infer((80, 0), (40, 40), (0, 80), (0, 0), (0, 80), (0, 80))
    first, last = r["first_change_sets"]
    assert first["possible_first_change_years"] == [2001, 2002]
    assert first["constant_leader_possible"] is False
    assert last["constant_leader_possible"] is True
    assert last["possible_first_change_years"] == []
    assert r["years"][3]["status"] == "zero_total"
    assert [x["status"] for x in r["transitions"]] == ["unresolved", "unresolved", "stable"]
    data = records((80, 0), (0, 80))
    for item in data[2:]:
        item["year"] += 1
    assert rank_confidence(data, sampling="iid_multinomial")["transitions"] == []
    assert infer((80, 0), (0, 80))["transitions"][0]["status"] == "change"


def test_all_two_form_three_year_leader_sets_match_enumeration():
    for sets in product(("A", "B", "AB"), repeat=3):
        rows = [dict(year=y, total=1, leader_set=list(s)) for y, s in enumerate(sets)]
        _, (window,) = _events(rows)
        possible = {next((i for i in (1, 2) if path[i] != path[i-1]), None) for path in product(*sets)}
        assert window["constant_leader_possible"] == (None in possible)
        assert set(window["possible_first_change_years"]) == possible - {None}


def test_exact_simultaneous_coverage_by_enumeration():
    # All 121 outcomes for two independent years with ten trials each.
    n = 10
    for p, q in ((.5, .5), (.2, .8), (.8, .8)):
        miss = 0.
        for x, y in product(range(n+1), repeat=2):
            result = infer((x, n-x), (y, n-y))
            true = [set("AB") if v == .5 else {"A" if v > .5 else "B"} for v in (p, q)]
            if any(not target.issubset(row["leader_set"]) for target, row in zip(true, result["years"])):
                mass = comb(n,x)*p**x*(1-p)**(n-x) * comb(n,y)*q**y*(1-q)**(n-y)
                miss += mass
        assert miss <= .05 + 1e-12


@pytest.mark.parametrize("data", [[], records((4,)), records((3, 4), (3,)), records((1.0, 2)),
                                  records((-1, 2)), records((True, 0)), records(("1e3", 2)),
                                  records((1, 2))*2, [dict(year=1, variant="A", frequency=".5")]])
def test_reject_invalid_panels(data):
    with pytest.raises(ValueError):
        rank_confidence(data, sampling="iid_multinomial")


@pytest.mark.parametrize("alpha", [0, 1, True, float("nan"), -1])
def test_require_valid_alpha(alpha):
    with pytest.raises(ValueError):
        infer((3, 4), alpha=alpha)


def test_cli_rejects_frequencies(tmp_path, capsys):
    p = tmp_path / "data.csv"
    p.write_text("year,variant,count\n2020,A,1\n2020,B,15\n", encoding="utf8")
    args = ["infer", str(p), "--sampling", "iid_multinomial"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["years"][0]["leader_set"] == ["B"]
    p.write_text("year,variant,frequency\n2020,A,.1\n2020,B,.2\n", encoding="utf8")
    with pytest.raises(SystemExit):
        main(args)
    with pytest.raises(ValueError, match="sampling"):
        rank_confidence(records((2,3)), sampling="books")
