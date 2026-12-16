"""Endpoint observables of the finite displacement-and-replacement model."""

from math import expm1, fsum

from .model import _survival_exponent, _top_size, finite_transition


def finite_observables(n0, n, tau, nu, *, c=.5, lag=1):
    """Summarize visible, outside-alive, and replacement endpoint probabilities.

    Each row tracks a tagged original identity. Destination positions are
    one-based, and the visible vector is indexed in rank order. Flux denotes
    one observation interval. Endpoint exit counts a tagged identity exactly
    when it is absent from the visible list at the end of the lag.
    """
    if type(n) is not int or type(n0) is not int or not 1 <= n0 <= n:
        raise ValueError("expected integer 1 <= N0 <= N")
    if type(c) not in (int, float) or not 0 < c < 1:
        raise ValueError("the top fraction must be strictly between zero and one")
    kernel = finite_transition(n, tau, nu, lag=lag)
    replacement = -expm1(_survival_exponent(n, nu, lag))
    top_size = _top_size(c, n0)
    rows = []
    for i, row in enumerate(kernel[:n0]):
        outside = fsum(row[n0:])
        # Complement sums can lose small changes when the diagonal rounds to 1.
        change = fsum((replacement, fsum(row[:i]), fsum(row[i+1:])))
        rows.append(dict(origin_rank=i+1, visible_displacement=row[:n0], alive_outside=outside,
                         replacement=replacement, position_change=change,
                         endpoint_exit=fsum((outside, replacement))))
    exit_mean = fsum(row["endpoint_exit"] for row in rows) / n0
    inertia = fsum(fsum(row[:top_size]) for row in kernel[:top_size]) / top_size if top_size else None
    result = dict(status="finite_model", N0=n0, N=n, p=n0/n, lag=lag, c=c, top_size=top_size,
                  c_effective=top_size/n0, by_rank=rows, endpoint_exit_mean=exit_mean, top_inertia=inertia)
    if lag == 1:
        result["mean_flux"] = exit_mean
    return result
