"""Independent exact examples for observation scope and deterministic bounds."""

import csv
from decimal import Decimal, localcontext
from itertools import product
import json
import math

import pytest

from ngram_dynamics import analyze
from temporal_rank.__main__ import main
from temporal_rank.observed import compare_zeros


def records(panel):
    return [dict(group="g", year=i, variant=name, frequency=score)
            for i, scores in enumerate(panel, 2000)
            for name, score in zip("ABC", scores, strict=True)]


def test_four_questions_and_calendar():
    rows = records([(".6", ".2", ".2"), (".4", ".4", ".2"), (".6", ".2", None),
                    (".1", ".3", ".2"), (".1", ".2", ".3"), ("0", "0", ".1")])
    report = analyze(rows, top_k=2, endpoint=2005, rank_evidence=True)
    group, = report["groups"]
    assert group["complete_years"] == 2
    ev = group["rank_evidence"]
    base, inc = ev["positive_only"], ev["include_returned_zero"]
    a, b, c, d, e, f = base["years"]
    assert a["full_order"] is None and a["leader"] == "A" and a["membership_status"] == "boundary_tie"
    assert b["leader"] is None and b["members"] == ["A", "B"]
    assert c["leader_status"] == c["membership_status"] == "missing"
    assert d["leader"] == "B" and e["leader"] == "C" and d["members"] == e["members"] == ["B", "C"]
    assert base["leader"]["adjacent_changes"] == base["leader"]["comparable_adjacent_transitions"] == 1
    assert base["membership"]["adjacent_changes"] == 0
    assert f["leader_status"] == "zero" and inc["years"][-1]["leader"] == "C"
    assert inc["leader"]["comparable_adjacent_transitions"] == 2
    assert report["pairs"][0]["rank_evidence"]["years"][2]["positive_only"] == "A"


def test_scopes_skip_construction_and_preserve_default(monkeypatch):
    import temporal_rank.dynamics as dynamics
    rows = records([(".2", ".3", ".4"), ("0", ".5", ".1")])
    default = analyze(rows, endpoint=2001)
    assert default == analyze(rows, endpoint=2001, pairs="all", rank_evidence=False)
    def fail(*args):
        pytest.fail("unrequested pair work")
    monkeypatch.setattr(dynamics, "combinations", fail)
    chosen = analyze(rows, endpoint=2001, pairs=[("g", "C", "A")], rank_evidence=True)
    pair, = chosen["pairs"]
    assert pair["first"] == "C" and pair["second"] == "A"
    a, b = pair["rank_evidence"]["years"]
    assert math.isclose(float(a["log_ratio"]), math.log(2), rel_tol=1e-14)
    assert b["log_ratio"] is None and b["include_returned_zero"] == "C"
    assert compare_zeros(chosen)["pair_scope"] == "selected"
    monkeypatch.setattr(dynamics, "_pair", fail)
    fast = analyze(rows, endpoint=2001, pairs="none")
    assert fast["groups"] == default["groups"] and fast["pairs"] == []
    assert compare_zeros(fast)["groups"][0]["pair_totals"]["possible_years"] == 0


@pytest.mark.parametrize("bad", [[], "x", None, ["gAB"], [("g", "A", "A")], [("g", "A", "D")],
                                 [("h", "A", "B")], [("g", "A", "B"), ("g", "B", "A")]])
def test_invalid_pair_plans(bad):
    with pytest.raises(ValueError):
        analyze(records([(".4", ".4", ".2")]), endpoint=2000, pairs=bad)


@pytest.mark.parametrize("bad", [-1, 1, True, "NaN", "", "1e-1001"])
def test_invalid_error(bad):
    with pytest.raises(ValueError):
        analyze(records([(".4", ".4", ".2")]), endpoint=2000, relative_error=bad)


def test_break_even_is_not_strict_and_logs_do_not_change_order():
    panel = [(".3", ".2", ".1"), ("1e-400", "2e-400", "1e-500"),
             (".1" + "0"*45 + "1", ".1", ".01"), (".1", ".1", ".01")]
    with localcontext() as ctx:
        ctx.prec = 3
        report = analyze(records(panel), endpoint=2003, relative_error=".2")
    a, b, c, d = report["pairs"][0]["rank_evidence"]["years"]
    assert Decimal(a["break_even"]) == Decimal(".2")
    assert a["guaranteed_positive_direction"] is False
    assert math.isclose(float(b["log_ratio"]), -math.log(2), rel_tol=1e-14)
    assert Decimal(c["log_ratio"]) > 0 and c["positive_only"] == "A"
    assert Decimal(d["log_ratio"]) == 0 and d["positive_only"] is None
    ev = report["groups"][0]["rank_evidence"]["positive_only"]
    assert ev["years"][0]["possible_strict_leaders"] == ["A"]
    assert ev["years"][0]["guaranteed_leader"] is False


def test_sharp_bounds_against_exhaustive_corner_assignments():
    # Units of 1/100. Independent +/- 20% scaled by five gives endpoints 4s and 6s.
    # The shared middle year can switch one edge, never both.
    calendar = [(60, 10, 5), (32, 30, 4), (5, 60, 10), (45, 41, 39),
                (50, 50, 10), (41, 39, 40), (35, 32, 27)]
    rows = records([[str(Decimal(s)/100) for s in year] for year in calendar])
    ev = analyze(rows, endpoint=2006, pairs="none", relative_error=".2")["groups"][0]["rank_evidence"]
    choices = []
    for year, row in zip(calendar, ev["positive_only"]["years"], strict=True):
        winners = set()
        if year.count(max(year)) == 1:
            for factors in product((4, 6), repeat=3):
                levels = [a*b for a, b in zip(year, factors, strict=True)]
                if levels.count(max(levels)) == 1:
                    winners.add("ABC"[levels.index(max(levels))])
        assert winners == set(row["possible_strict_leaders"])
        choices.append(winners or {None})
    counts = [sum(a != b for a, b in zip(seq, seq[1:]) if a and b) for seq in product(*choices)]
    bounds = ev["positive_only"]["leader_sensitivity"]
    assert (bounds["min_changes"], bounds["max_changes"]) == (min(counts), max(counts))
    short = analyze(rows, endpoint=2002, relative_error=".2")["groups"][0]["rank_evidence"]
    fixed = short["positive_only"]["leader_sensitivity"]
    assert fixed["min_changes"] == fixed["max_changes"] == 1


def test_cli_parity_and_no_implicit_trend_changes(tmp_path, capsys):
    rows = records([(".3", ".2", ".1")])
    path = tmp_path / "example.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, fieldnames=rows[0])
        out.writeheader()
        out.writerows(rows)
    args = [str(path), "--endpoint", "2000", "--pair", "g", "B", "A", "--relative-error", ".01"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out) == analyze(rows, endpoint=2000, pairs=[("g", "B", "A")],
                                                         relative_error=".01")
    for extra in (["--no-pairs"], ["--method", "trend"]):
        with pytest.raises(SystemExit) as error:
            main(args + extra)
        assert error.value.code == 2


@pytest.mark.parametrize("places", [18, 32, 33, 34, 36, 60])
def test_log_sign_when_display_ratio_rounds_to_one(places):
    rows = records([(".1" + "0"*places + "2", ".1", ".01")])
    for a, b, sign in (("A", "B", 1), ("B", "A", -1)):
        pair, = analyze(rows, endpoint=2000, pairs=[("g", a, b)], rank_evidence=True)["pairs"]
        log = Decimal(pair["rank_evidence"]["years"][0]["log_ratio"])
        assert log * sign > 0


def test_installed_example():
    from ngram_dynamics import example_records
    group, = analyze(example_records(), endpoint=2004, pairs="none", rank_evidence=True)["groups"]
    assert group["rank_evidence"]["positive_only"]["leader"]["adjacent_changes"] == 1
