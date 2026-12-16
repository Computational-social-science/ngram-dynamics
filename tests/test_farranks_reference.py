"""Pinned Farranks 9b661fb witnesses. Never import upstream code or unpickle data."""

import math

import pytest

from ngram_dynamics import analyze, finite_observables
from temporal_rank import finite_observables as trd_finite
from temporal_rank.model import fit_model
from temporal_rank.validation import author_solver


def measures(sequence, k=None):
    records = [
        dict(group="fixture", year=2000 + i, variant=name, frequency=f"0.{len(order)-j}")
        for i, order in enumerate(sequence) for j, name in enumerate(order)
    ]
    group = analyze(records, endpoint=1999+len(sequence), top_k=k)["groups"][0]
    return group["measures"]


def test_membership_displacement_and_distinctness_are_separate():
    observations = ["AB", "BA", "AB"]
    full = measures(observations)
    top = measures(observations, 1)
    assert full["change"][0]["C_R"] == top["flux"]["mean"] == 1
    assert full["flux"]["mean"] == full["turnover"]["mean_rate"] == 0
    assert top["turnover"]["mean_rate"] == 0.5
    assert finite_observables is trd_finite
    closed = finite_observables(2, 2, 1, 0)
    leader = finite_observables(1, 2, 1, 0)
    assert closed["mean_flux"] == leader["by_rank"][0]["replacement"] == 0
    assert closed["by_rank"][0]["position_change"] == closed["top_inertia"] == leader["mean_flux"] == .5


@pytest.mark.parametrize("sequence,k,primary,inclusive", [
    (["AB","BA","AB","AB"], 2, 1/3, None),
    (["ABC","BAC","BAC","ACB","CAB"], 3, 1/4, 7/8),
    (["ABCD","BCDA","CDBA","DCAB","DABC"], 3, 1/4, 5/8),
])
def test_success_threshold_conventions(sequence, k, primary, inclusive):
    data = measures(sequence, k)
    assert data["inertia"][0]["value"] == primary
    alt = data["success_surprise"][0]["farranks_zero_based_inclusive"]
    if inclusive is None:
        assert alt["rows"]["bottom"]["denominator"] == 0
        assert alt["rows"]["bottom"]["probabilities"]["top"] is None
    else:
        assert alt["rows"]["top"]["probabilities"]["top"] == inclusive


def test_full_precision_english_equation_root_and_author_minimum_differ():
    # params_model_english.pkl, SHA-256
    # 0ed22df9eec2c19fedca2f66cb96923581bc55a198ed9f91b700c00a16e4dfc3
    n0, n, flux, rate, inertia = 17750, 124464, .12719367254578515, .01805422323732183, .8928361664954725
    fit = fit_model(n0, n, flux, rate, inertia)
    assert fit["tau"] == pytest.approx(.15717351914102878, abs=1e-12)
    assert fit["nu"] == pytest.approx(.0028504728810302797, abs=1e-13)
    assert abs(fit["residuals"]["mean_flux"]) < 1e-12
    assert abs(fit["residuals"]["turnover_rate"]) < 1e-12
    reference = author_solver(n0, n, flux, rate)
    assert reference["converged"]
    assert reference["tau"] == pytest.approx(.15655876802012186, abs=1e-9)
    assert reference["nu"] == pytest.approx(.0028516483258851583, abs=1e-11)
    p = n0/n
    residual = 1-math.exp(-reference["nu"])*(p+(1-p)*math.exp(-reference["tau"]))-flux
    assert residual == pytest.approx(-.0004482492433050822, abs=1e-9)
    assert abs(fit["tau"] - reference["tau"]) > .0005
    rounded = fit_model(n0, n, .1272, .0181, .8928)
    assert abs(rounded["tau"] - .1566) > .0005  # Preserve the failed Table S2 comparison.


def test_full_precision_cities_and_three_slot_inertia():
    # params_model_Cities_UK.pkl, SHA-256
    # 19ee40eb70ec9d36e3c951acc23fff03424702cd62cc3ec3be079011eb46929b
    cities = fit_model(458, 458, 0, 0, .9517391304347826)
    assert cities["tau"] == pytest.approx(.1015032302580683, abs=1e-12)
    assert cities["nu"] == 0
    fitted = fit_model(3, 3, 0, 0, 117/134)
    finite = finite_observables(3, 3, fitted["tau"], fitted["nu"])
    assert finite["top_inertia"] == pytest.approx(.6859295554211094, abs=1e-12)
    assert fitted["predicted"]["inertia"] - finite["top_inertia"] > .18
