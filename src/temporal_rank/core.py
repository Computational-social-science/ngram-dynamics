"""Gaussian local linear trend estimation and multiplicity adjustment."""

import math
from statistics import NormalDist
import warnings

import numpy as np
from statsmodels.stats.multitest import multipletests
from statsmodels.tsa.statespace.structural import UnobservedComponents


Z = NormalDist().inv_cdf(0.975)


def log_ratio(first, second):
    """Return aligned log ratios with NaNs for missing and nonpositive entries."""
    first = np.asarray(first, dtype=float)
    second = np.asarray(second, dtype=float)
    if first.ndim != 1 or first.shape != second.shape:
        raise ValueError("expected two aligned one-dimensional annual series")
    if any(np.any(np.isinf(series) | (series < 0) | (series > 1)) for series in (first, second)):
        raise ValueError("Viewer frequencies must be fractions in [0, 1] or missing")
    values = np.full(first.shape, np.nan)
    observed = np.isfinite(first) & np.isfinite(second) & (first > 0) & (second > 0)
    a, b = first[observed], second[observed]
    # Nearby positive floats have an exact difference. Avoid subtracting two
    # rounded logarithms there, and avoid forming a potentially overflowing
    # or underflowing ratio for widely separated inputs.
    close = np.abs(a-b) <= np.minimum(a,b)
    ratios = np.empty_like(a)
    ratios[close] = np.log1p((a[close]-b[close])/b[close])
    ratios[~close] = np.log(a[~close]) - np.log(b[~close])
    values[observed] = ratios
    return values


def error_class(response):
    observed = response[np.isfinite(response)]
    if len(observed) <= 5:
        return "too_few_observations"
    if np.ptp(observed) == 0:
        return "constant"
    return ""


def fit(response):
    response = np.asarray(response, dtype=float)
    if response.ndim != 1 or np.any(np.isinf(response)):
        raise ValueError("expected a one-dimensional response with finite values or NaNs")
    error = error_class(response)
    if error:
        return None, error
    engine = UnobservedComponents(response, level="local linear trend", use_exact_diffuse=True)
    if engine.param_names != ["sigma2.irregular", "sigma2.level", "sigma2.trend"]:
        raise RuntimeError("unexpected variance parameters for local linear trend")
    for method in ("lbfgs", "powell"):
        try:
            with warnings.catch_warnings(record=True):
                warnings.simplefilter("always")
                result = engine.fit(method=method, maxiter=100, disp=False)
            mean = result.smoothed_state[0]
            variance = result.smoothed_state_cov[0, 0]
            if (result.mle_retvals.get("converged", False)
                    and np.all(np.isfinite(result.params) & (result.params >= 0))
                    and np.isfinite(result.llf) and np.all(np.isfinite(mean))
                    and np.all(np.isfinite(variance) & (variance >= -1e-12))):
                return result, method
        except (ValueError, RuntimeError, FloatingPointError, np.linalg.LinAlgError):
            continue
    return None, "no_converged_finite_fit"


def interval(mean, se):
    lo, hi = mean - Z*se, mean + Z*se
    direction = (1 if lo > 0 else -1 if hi < 0 else 0) if se > 0 else 0
    return lo, hi, direction


def pvalue(mean, se):
    if se == 0:
        return 1.0
    return math.erfc(abs(mean / se)/math.sqrt(2))


def states(result):
    """Return one-dimensional smoothed level and variance arrays in calendar order."""
    mean = result.smoothed_state[0]
    variance = np.maximum(0, result.smoothed_state_cov[0, 0])
    return mean, variance


def predict(result):
    """Return one-step observation forecast and prediction variance."""
    forecast = result.get_forecast(steps=1)
    return tuple(float(np.ravel(field)[0]) for field in
                 (forecast.predicted_mean, forecast.var_pred_mean))


def adjust(p_values, alpha=.05):
    """Return Benjamini–Yekutieli rejection flags and adjusted p-values."""
    rejected, adjusted, _, _ = multipletests(p_values, alpha=alpha, method="fdr_by")
    return rejected, adjusted
