from math import nextafter

import pytest

from temporal_rank import integrate


def test_linear_crossing_signed_and_absolute_area():
    result = integrate([2000, 2001], [.2, .2], [.1, .5])
    assert result["common_observed_years"] == 2
    assert result["common_duration_years"] == 1
    assert result["status"] == "complete"
    assert result["first_auc"] == pytest.approx(.2)
    assert result["second_auc"] == pytest.approx(.3)
    assert result["net"] == pytest.approx(-.1)
    assert result["positive_magnitude"] == pytest.approx(.0125)
    assert result["negative_magnitude"] == pytest.approx(.1125)
    assert result["gross"] == pytest.approx(.125)
    left, right = result["leader_intervals"]
    assert (left["leader"], right["leader"]) == ("first", "second")
    assert left["end_year"] == right["start_year"] == 2000.25


def test_gap_breaks_area_and_merges_adjacent_observed_pieces():
    result = integrate(range(2000, 2007), [.2, .3, .2, None, .1, .2, .3], [0]*7)
    assert result["status"] == "gaps"
    assert result["common_duration_years"] == 4
    assert result["common_observed_years"] == 6
    assert result["first_auc"] == pytest.approx(.9)
    assert result["second_auc"] == 0
    assert result["coverage"] == [
        dict(start_year=2000, end_year=2002), dict(start_year=2004, end_year=2006)]
    assert [(row["leader"], row["start_year"], row["end_year"]) for row in result["leader_intervals"]] == [
        ("first", 2000, 2002), ("first", 2004, 2006)]


def test_zero_duration_and_complete_returned_zeros_differ():
    isolated = integrate([2000, 2001, 2002], [0, None, 0], [0, 0, 0])
    assert isolated["status"] == "no_common_interval" and isolated["net"] is None
    assert isolated["common_duration_years"] == 0 and isolated["common_observed_years"] == 2
    single = integrate([2000], [.1], [None])
    assert single["status"] == "single_year" and single["gross"] is None
    zero = integrate([2000, 2001], [0, 0], [0, 0])
    assert zero["status"] == "complete" and zero["signal_status"] == "all_zero"
    assert zero["gross"] == zero["net"] == zero["first_auc"] == zero["second_auc"] == 0
    equal = integrate([2000, 2001], [0, .4], [0, .4])
    assert equal["signal_status"] == "equal" and equal["gross"] == 0
    assert equal["leader_intervals"][0]["leader"] == "tie"


def test_subnormal_areas_keep_observed_direction_and_accumulate_before_rounding():
    smallest = nextafter(0., 1.)
    one_interval = integrate([2020, 2021], [0., smallest], [0., 0.])
    assert one_interval["signal_status"] == "different"
    assert one_interval["positive_magnitude"] == 0
    two_intervals = integrate([2020, 2021, 2022], [0., smallest, 0.], [0., 0., 0.])
    assert two_intervals["first_auc"] == two_intervals["net"] == two_intervals["gross"] == smallest
    leader, = two_intervals["leader_intervals"]
    assert leader["leader"] == "first" and leader["magnitude"] == smallest


def test_swapping_series_negates_net_and_preserves_coverage_and_gross():
    years = range(2000, 2007)
    first, second = [.1, .7, .2, None, .3, 0, .8], [.3, .3, .4, .8, .1, 0, .3]
    forward, back = integrate(years, first, second), integrate(years, second, first)
    assert forward["net"] == -back["net"]
    assert forward["gross"] == back["gross"]
    assert forward["coverage"] == back["coverage"]
    assert forward["first_auc"] == back["second_auc"]
    assert forward["positive_magnitude"] == back["negative_magnitude"]


def test_integrator_rejects_misalignment():
    with pytest.raises(ValueError, match="consecutive"):
        integrate([2020, 2022], [.1, .1], [.1, .1])
    with pytest.raises(ValueError, match="aligned"):
        integrate([2020, 2021], [.1], [.1, .1])


def test_integrator_rejects_large_integer_fraction_without_converting_to_float():
    with pytest.raises(ValueError, match="fractions"):
        integrate([2020, 2021], [10**400, 0], [0, 0])
