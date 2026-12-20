"""Regression checks for valid extreme inputs and rejected model arguments."""

from decimal import Decimal, localcontext
import math

import pytest

from temporal_rank.model import finite_transition, fit_model, subsample
from temporal_rank.validation import author_solver, calibrate, simulate


def test_finite_transition_preserves_subnormal_moves_at_long_lags():
    tau, lag = math.ulp(0.), 10**323
    # With two identities each microstep flips the tagged rank with
    # probability tau/2. The odd-flip probability has this closed form.
    with localcontext() as context:
        context.prec = 400
        expected = float((1 - (1 - Decimal(tau))**(2*lag))/2)
    matrix = finite_transition(2, tau, 0, lag=lag)
    assert expected > .3
    assert matrix[0][1] == pytest.approx(expected, rel=1e-14)
    assert matrix[1][0] == pytest.approx(expected, rel=1e-14)
    assert matrix[0][0] == pytest.approx(1 - expected, rel=1e-14)


def test_certain_replacement_accepts_integer_and_float_at_long_lags():
    for nu in (1, 1.0):
        assert finite_transition(2, 0, nu, lag=10**330) == [[0., 0.], [0., 0.]]


def test_s53_supports_long_spacing_and_large_finite_turnover_horizon():
    quiet = fit_model(2, 2, 0, 0, 1)
    moving = fit_model(2, 2, 0, 0, .8)
    result = subsample(moving, 10**330, intervals=10**330)
    assert result["status"] == "predicted"
    assert result["tau"] == 1
    assert result["turnover"] == 1
    assert result["turnover_rate"] == 0
    assert subsample(quiet, 10**330, intervals=10**330)["turnover"] == 1


def test_s38_does_not_lose_arrivals_when_decay_exceeds_float_range():
    # At this horizon the exponential term is zero to binary64 precision.
    # The scaled cumulative count tends to (1 + tau)/(1 + p*tau).
    fit = dict(status="fitted", p=.9, c=.5, tau=1., nu=1.)
    horizon = 10**308
    result = subsample(fit, 1, intervals=horizon)
    assert result["status"] == "predicted"
    assert result["turnover"]/(horizon) == pytest.approx(2/1.9, rel=1e-14)
    assert result["turnover_rate"] == pytest.approx(2/1.9, rel=1e-14)


def test_model_validation_rejects_huge_invalid_probabilities():
    huge = 10**400
    for action in (lambda: fit_model(2, 3, huge, 0, .7),
                   lambda: simulate(1, 1, huge, 0, 2),
                   lambda: finite_transition(2, 0, huge)):
        with pytest.raises(ValueError):
            action()


def test_author_comparison_reports_collapsed_open_bracket():
    pytest.importorskip("scipy")
    with pytest.raises(ValueError, match="no representable interior"):
        author_solver(9, 10, .2, math.ulp(0.))


def test_author_comparison_preserves_tiny_positive_numerator():
    pytest.importorskip("scipy")
    p, rate = .9, 1e-200
    fit = author_solver(9, 10, .2, rate)
    nu = fit["nu"]
    with localcontext() as context:
        context.prec = 80
        real_nu, real_rate = Decimal(nu), Decimal(rate)
        expected = real_nu*(real_rate-real_nu)/(real_nu-Decimal(p*rate))
    assert fit["tau"] == pytest.approx(float(expected), abs=0, rel=1e-14)


def test_calibration_checks_original_candidates_before_deduplicating():
    fit = fit_model(4, 10, .2, .1, .9)
    for candidates in ([7, 7.0], [7.0, 7], [7, []]):
        with pytest.raises(ValueError, match="candidates must be integers"):
            calibrate(fit, 5, candidates, replicates=1)
    repeated = calibrate(fit, 5, iter((7, 7)), replicates=1)
    single = calibrate(fit, 5, [7], replicates=1)
    assert repeated == single
