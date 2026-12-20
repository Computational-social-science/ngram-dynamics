import csv
import json
from math import exp, isfinite, log1p, nextafter
import subprocess
import sys

import pytest

from temporal_rank import core, fit_trend
from temporal_rank.api import _without_cycles


def planted(group="Usage / café", variants=("first form", "other+form")):
    first, other = variants
    rows = []
    for index, center in enumerate([.8]*10 + [-.8]*10 + [.8]*10):
        year = 2000 + index
        ratio = center + (index % 3 - 1)*.03
        rows.extend((dict(group=group, year=year, variant=first, frequency=.01*exp(ratio)),
                     dict(group=group, year=year, variant=other, frequency=.01)))
    return rows


def test_fit_recovers_reversal_and_return():
    data = planted()
    report = fit_trend(data, endpoint=2029)
    pair, = report["pairs"]
    assert pair["supported_years"] == 30
    assert pair["fit_status"] in {"lbfgs", "powell"}
    for year, leader in [(2004, "first form"), (2014, "other+form"), (2024, "first form")]:
        row = pair["years"][year-2000]
        assert row["higher"] == leader
        assert row["year"] == year
        assert row["standard_error"] > 0
    assert pair["endpoint"]["higher"] == "first form"
    assert pair["endpoint"]["adjusted_p_value"] == pair["endpoint"]["p_value"]
    assert pair["endpoint"]["passes_by"] is True
    assert fit_trend(reversed(data), endpoint=2029) == report
    # A valid future record may introduce another group and does not change the fit or family.
    assert fit_trend([*data, dict(group="later", year=2030, variant="later form", frequency=.4)],
                   endpoint=2029) == report


def test_gap_observed_zero_and_positive_tie_remain_distinct():
    data = [r for r in planted() if r["year"] != 2007]
    for row in data:
        if row["variant"] == "first form":
            if row["year"] == 2008:
                row["frequency"] = " "
            elif row["year"] in (2009, 2029):
                row["frequency"] = 0
            elif row["year"] == 2010:
                row["frequency"] = .01
    pair, = fit_trend(data, endpoint=2029)["pairs"]
    for index in (7, 8):
        row = pair["years"][index]
        assert row["observation"] == "missing"
        assert row["higher"] is None
        assert row["log_ratio"] is not None
    one_zero, tie = pair["years"][9:11]
    assert one_zero["observation"] == "one_zero" and one_zero["higher"] is None
    assert tie["observation"] == "positive_tie" and tie["observed_higher"] is None
    assert pair["endpoint"]["observation"] == "one_zero"
    assert pair["endpoint"]["higher"] is pair["endpoint"]["adjusted_p_value"] is None


def test_constant_tie_and_unobserved_endpoint_withhold():
    data = [
        dict(group="all ties", year=year, variant=variant, frequency=.1)
        for year in range(2010, 2020) for variant in ("a", "b")
    ]
    pair, = fit_trend(data, endpoint=2020)["pairs"]
    assert pair["years"][0]["observation"] == "positive_tie"
    assert pair["years"][0]["status"] == "constant"
    assert all(row["higher"] is None for row in pair["years"])
    assert pair["endpoint"]["status"] == "missing"


def test_trend_observed_order_uses_exact_frequencies(monkeypatch):
    data = [
        dict(group="g", year=2022, variant=form, frequency=value)
        for form, value in (("a", "0.5000000000000000000000000001"), ("b", "0.5"))
    ]
    original_fit = core.fit

    def check_response(response):
        assert response[0] == pytest.approx(2e-28, rel=1e-15, abs=0)
        return original_fit(response)

    monkeypatch.setattr(core, "fit", check_response)
    pair, = fit_trend(data, endpoint=2022)["pairs"]
    endpoint = pair["endpoint"]
    assert endpoint["observation"] == "positive_unequal"
    assert (endpoint["observed_higher"], endpoint["observed_lower"]) == ("a", "b")
    assert endpoint["fractions"] == {"a": "0.5000000000000000000000000001", "b": "0.5"}
    assert endpoint["status"] == "too_few_observations"


def test_log_ratio_preserves_close_changes_and_handles_extreme_pairs():
    first = nextafter(1e-100, 1.)
    close, extreme = core.log_ratio([first, nextafter(0., 1.)], [1e-100, 1.])
    assert close == log1p((first-1e-100)/1e-100) > 0
    assert isfinite(extreme) and extreme < -700


def test_cycle_filter_withholds_only_edges_in_directed_cycles():
    def edge(a, b):
        return dict(higher=a, lower=b, status="ordered")
    loop = [edge("a", "b"), edge("b", "c"), edge("c", "a")]
    outside = edge("a", "d")
    separate = edge("a", "b")
    assert _without_cycles([*(("x", row) for row in loop+[outside]), ("y", separate)]) == 3
    assert all(row == dict(higher=None, lower=None, status="cycle_withheld") for row in loop)
    assert outside == edge("a", "d") and separate == edge("a", "b")


def test_family_includes_pairs_without_endpoint_support():
    records = [*planted(), *[dict(row, group="unconfirmed", frequency=None) for row in planted()]]
    report = fit_trend(records, endpoint=2029)
    assert report["endpoint_adjustment"]["hypotheses"] == 2
    constant = next(p for p in report["pairs"] if p["group"] == "unconfirmed")
    assert constant["endpoint"]["p_value"] is None
    assert constant["endpoint"]["passes_by"] is False


def test_pointwise_bounds_and_endpoint_by_are_separate(monkeypatch):
    # One converged trajectory with a planted uncertain state followed by a
    # pointwise positive state whose p-value exceeds the two-pair BY cutoff.
    marker = object()
    fits = iter(((marker, "planted"), (None, "too_few_observations")))
    monkeypatch.setattr(core, "fit", lambda _: next(fits))
    monkeypatch.setattr(core, "states", lambda _: ([.1, 2.1], [1, 1]))
    data = [
        dict(group=group, variant=variant, year=year, frequency=value)
        for group, value in (("g1", .2), ("g2", None)) for variant in ("a", "b")
        for year in (2021, 2022)
    ]
    first, second = fit_trend(data, endpoint=2022)["pairs"]
    uncertain, directed = first["years"]
    assert uncertain["confidence_95"][0] < 0 < uncertain["confidence_95"][1]
    assert uncertain["higher"] is None and uncertain["status"] == "interval_includes_zero"
    assert directed["higher"] == "a" and directed["observation"] == "positive_tie"
    assert first["endpoint"]["higher"] is None and first["endpoint"]["status"] == "by_not_rejected"
    assert first["endpoint"]["adjusted_p_value"] > .05
    assert second["endpoint"]["status"] == "missing"


@pytest.mark.parametrize("value", [True, "-.01", "1.1", "1e-5000", "NaN", "Infinity", "invalid"])
def test_rejects_corrupt_frequencies(value):
    data = planted()
    data[0]["frequency"] = value
    with pytest.raises(ValueError, match="[Ff]requency|fraction"):
        fit_trend(data, endpoint=2029)


def test_rejects_duplicate_year_and_impossible_window():
    data = planted()
    with pytest.raises(ValueError, match="Duplicate"):
        fit_trend([*data, dict(data[0], year="2000")], endpoint=2029)
    with pytest.raises(ValueError, match="integer year"):
        fit_trend([dict(data[0], year="2000.5")], endpoint=2029)
    with pytest.raises(ValueError, match="start_year"):
        fit_trend(data, endpoint=2029, start_year=2030)


def test_cli_from_unrelated_directory(tmp_path):
    file = tmp_path/"frequencies.csv"
    data = planted()
    with file.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(data[0]))
        writer.writeheader()
        writer.writerows(data)
    cmd = [sys.executable, "-B", "-m", "temporal_rank", str(file), "--endpoint", "2029", "--method", "trend"]
    process = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True, check=True)
    assert json.loads(process.stdout) == fit_trend(data, endpoint=2029)
    file.write_text("group,year,variant,frequency\ng,2029,x\n", encoding="utf8")
    corrupt = subprocess.run(cmd, cwd=tmp_path, capture_output=True, text=True)
    assert corrupt.returncode == 2
    assert "Incomplete or overlong CSV row" in corrupt.stderr


@pytest.mark.parametrize(("first", "second", "direction"), [
    ("0.100000000000000001", "0.100000000000000000", "first"),
    ("0.100000000000000000", "0.100000000000000001", "second"),
])
def test_trend_area_preserves_decimal_direction(first, second, direction):
    pairs = [(first, second)] * 2
    area = _area_for_decimal_pairs(pairs)
    assert area["signal_status"] == "different"
    assert area["gross"] == pytest.approx(1e-18, abs=0, rel=1e-14)
    assert area["net"] == pytest.approx(1e-18 if direction == "first" else -1e-18, abs=0, rel=1e-14)
    interval, = area["leader_intervals"]
    assert interval["leader"] == direction
    assert interval["magnitude"] == pytest.approx(1e-18, abs=0, rel=1e-14)


def _area_for_decimal_pairs(pairs):
    from decimal import Inexact, localcontext

    data = [
        dict(group="g", year=year, variant=form, frequency=value)
        for year, pair in enumerate(pairs, 2000)
        for form, value in zip(("a", "b"), pair, strict=True)
    ]
    with localcontext() as context:
        # Caller context settings must not change the direction or crossing.
        context.prec = 4
        context.traps[Inexact] = True
        report = fit_trend(data, endpoint=1999 + len(pairs))
    return json.loads(json.dumps(report, allow_nan=False))["pairs"][0]["area"]


@pytest.mark.parametrize("swap", [False, True])
def test_trend_area_preserves_crossing_below_float_difference_resolution(swap):
    # Both raw levels are representable as floats. Their differences are
    # smaller than the smallest float. The first difference is one third
    # of the magnitude of the second difference, so the crossing is at .25.
    base = "0.1"
    first = base + "0"*359 + "1"
    second = base + "0"*359 + "3"
    pairs = [(first, base), (base, second)]
    area = _area_for_decimal_pairs([p[::-1] for p in pairs] if swap else pairs)
    assert area["signal_status"] == "different"
    assert area["gross"] == area["net"] == 0
    early, late = area["leader_intervals"]
    assert early["leader"] == ("second" if swap else "first")
    assert late["leader"] == ("first" if swap else "second")
    assert early["end_year"] == late["start_year"] == 2000.25
    assert early["duration_years"] == .25
    assert late["duration_years"] == .75


def test_trend_area_measures_both_sides_of_a_small_crossing():
    area = _area_for_decimal_pairs([
        ("0.100000000000000001", "0.1"),
        ("0.1", "0.100000000000000003"),
    ])
    assert area["positive_magnitude"] == pytest.approx(1.25e-19, abs=0, rel=1e-14)
    assert area["negative_magnitude"] == pytest.approx(1.125e-18, abs=0, rel=1e-14)
    assert area["net"] == pytest.approx(-1e-18, abs=0, rel=1e-14)
    assert area["gross"] == pytest.approx(1.25e-18, abs=0, rel=1e-14)
    earlier, later = area["leader_intervals"]
    assert earlier["end_year"] == later["start_year"] == 2000.25


def test_trend_passes_the_decimal_near_ratio_to_the_fitted_model(monkeypatch):
    delta = 6e-17
    pair = [("0.50000000000000006", "0.5")]
    original_fit = core.fit

    def check_response(response):
        assert response[0] == pytest.approx(log1p(delta/.5), rel=1e-14, abs=0)
        return original_fit(response)

    monkeypatch.setattr(core, "fit", check_response)
    _area_for_decimal_pairs(pair)


def test_trend_rejects_integer_alpha_that_cannot_be_a_probability():
    with pytest.raises(ValueError, match="alpha"):
        fit_trend(planted(), endpoint=2029, alpha=10**400)


def test_trend_preserves_well_separated_model_inputs(monkeypatch):
    original_fit = core.fit
    reference = core.log_ratio([.3, .2], [.2, .3])

    def check_response(response):
        assert list(response) == list(reference)
        return original_fit(response)

    monkeypatch.setattr(core, "fit", check_response)
    _area_for_decimal_pairs([(".3", ".2"), (".2", ".3")])
