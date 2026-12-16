import csv
import json
from copy import deepcopy

import pytest

from temporal_rank import analyze
from temporal_rank.__main__ import main
from temporal_rank.observed import compare_zeros


def panel(rows, variants="ABC"):
    return [
        dict(group="example", year=year, variant=variant, frequency=value)
        for year, values in rows.items()
        for variant, value in zip(variants, values, strict=True)
    ]


def test_added_pair_years_changes_and_denominators():
    rows = panel({
        2000: ("2E-1000", "1E-1000", ".2"),
        2001: ("0", "3E-1000", ".2"),
        2002: ("0", "0", ".2"),
        2003: ("2E-1000", "0", ".2"),
        2005: ("0", "3E-1000", None),
        2006: (".1", "0.10", ".2"),
    })
    report = analyze(rows, endpoint=2006, top_k=1, stride=2)
    original = deepcopy(report)
    group, = compare_zeros(report)["groups"]
    assert report == original
    pair = group["pairs"][0]
    assert (pair["first"], pair["second"]) == ("A", "B")
    assert pair["counts"] == dict(
        possible_years=7, possible_adjacent_transitions=6,
        positive_only=dict(ordered_years=1, comparable_adjacent_transitions=0, adjacent_changes=0),
        include_returned_zero=dict(ordered_years=4, comparable_adjacent_transitions=1, adjacent_changes=1),
        added_ordered_years=3, added_comparable_adjacent_transitions=1, added_adjacent_changes=1,
    )
    assert group["pair_totals"] == dict(
        possible_years=21, possible_adjacent_transitions=18,
        positive_only=dict(ordered_years=7, comparable_adjacent_transitions=1, adjacent_changes=0),
        include_returned_zero=dict(ordered_years=14, comparable_adjacent_transitions=7, adjacent_changes=1),
        added_ordered_years=7, added_comparable_adjacent_transitions=6, added_adjacent_changes=1,
    )
    assert group["coverage"] == dict(
        missing=4, zero=5, positive=12,
        by_variant={
            "A": dict(missing=1, zero=3, positive=3, min_positive="2E-1000", min_positive_year=2000),
            "B": dict(missing=1, zero=2, positive=4, min_positive="1E-1000", min_positive_year=2000),
            "C": dict(missing=2, zero=0, positive=5, min_positive="0.2", min_positive_year=2000),
        },
    )


@pytest.mark.parametrize(("values", "pair_status", "order", "menu_status"), [
    (("0", "1E-5000", ".2"), "ordered", ["B", "A"], "ranked"),
    (("1E-5000", "0", ".2"), "ordered", ["A", "B"], "ranked"),
    ((None, "0", ".2"), "missing", None, "missing"),
    (("0", "0.00", ".2"), "double_zero", None, "tie"),
    (("1E-5000", "10E-5001", ".2"), "positive_tie", None, "tie"),
    (("0", "1E-5000", None), "ordered", ["B", "A"], "missing"),
    (("0", "1E-5000", "1E-5000"), "ordered", ["B", "A"], "tie"),
])
def test_endpoint_orders_require_distinct_returned_observations(values, pair_status, order, menu_status):
    rows = panel({2000: values})
    report = analyze(rows, endpoint=2000, top_k=1)
    comparison = compare_zeros(report)
    later = panel({2001: (".1", ".2", ".3", ".4")}, variants="ABCD")
    assert compare_zeros(analyze(rows + later, endpoint=2000, top_k=1)) == comparison

    group, = comparison["groups"]
    pair = group["pairs"][0]["endpoint"]
    assert pair["include_returned_zero"] == dict(status=pair_status, order=order)
    assert pair["first_fraction"] == report["pairs"][0]["years"][0]["first_fraction"]
    assert pair["second_fraction"] == report["pairs"][0]["years"][0]["second_fraction"]
    assert pair["positive_only"]["order"] is None
    menu = group["full_menu"]["endpoint"]
    assert menu["include_returned_zero"] == dict(
        status=menu_status, order=["C", *order] if menu_status == "ranked" else None,
        visible_order=["C"] if menu_status == "ranked" else None,
    )
    assert menu["positive_only"]["order"] is None


def test_menu_counts_visible_order_after_full_menu_validation():
    rows = panel({2000: (".2", ".1", "0"), 2001: (".2", "0", ".1"), 2002: (".3", ".1", ".1")})
    group, = compare_zeros(analyze(rows, endpoint=2002, top_k=1))["groups"]
    counts = group["full_menu"]["counts"]
    assert counts["positive_only"] == dict(ordered_years=0, comparable_adjacent_transitions=0,
                                           adjacent_changes=0)
    assert counts["include_returned_zero"] == dict(ordered_years=2, comparable_adjacent_transitions=1,
                                                   adjacent_changes=0)


def test_opt_in_csv_and_trend_rejection(tmp_path, capsys):
    rows = panel({2000: (".2", "0", "1E-5000")})
    path = tmp_path / "observations.csv"
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    args = [str(path), "--endpoint", "2000"]
    assert main(args) == 0
    original = json.loads(capsys.readouterr().out)
    assert main([*args, "--compare-zeros"]) == 0
    compared = json.loads(capsys.readouterr().out)
    assert compared.pop("zero_comparison") == compare_zeros(original)
    assert compared == original
    with pytest.raises(SystemExit) as error:
        main([*args, "--compare-zeros", "--method", "trend"])
    assert error.value.code == 2
    assert "--compare-zeros requires --method dynamics" in capsys.readouterr().err
    with pytest.raises(ValueError, match="requires a Temporal Rank Dynamics analysis report"):
        compare_zeros({"method": "trend"})


def test_verified_viewer_opt_in_computes_comparison(exported_run, capsys):
    args = [str(exported_run), "--viewer-family", "over+correction", "--endpoint", "2000", "--compare-zeros"]
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    comparison = report.pop("zero_comparison")
    assert comparison == compare_zeros(report)
    group, = comparison["groups"]
    assert group["full_menu"]["endpoint"]["include_returned_zero"]["order"] == [
        "over-correction", "over correction", "overcorrection",
    ]
    assert report["viewer_source"]["manifest_sha256"]
    for path in (exported_run / "raw").glob("*.json"):
        path.write_bytes(b"corrupt")
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 2
    assert "Cannot verify usage-frequency Viewer run" in capsys.readouterr().err
