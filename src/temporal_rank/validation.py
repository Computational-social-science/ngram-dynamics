"""Opt-in numerical validation of the Iñiguez et al. finite ranking model."""

import math
from random import Random
from statistics import fmean
import sys

from .model import _top_size, fit_model


def _check_work(n, observations, repetitions, limit):
    if any(type(x) is not int or x < 1 for x in (n,repetitions,limit)):
        raise ValueError("system size, repetitions and work limit must be positive integers")
    if type(observations) is not int or observations < 2:
        raise ValueError("at least two observations are required")
    steps = repetitions*n*(observations-1)
    if steps > limit:
        raise ValueError(f"requested {steps} microsteps exceed max_microsteps={limit}")
    return steps


def simulate(n0,n,tau,nu,observations,*,c=.5,seed=0,max_microsteps=20_000_000):
    """Simulate SI S4.1 with N microsteps per observation and unique entrants."""
    steps = _check_work(n,observations,1,max_microsteps)
    if type(n0) is not int or not 1 <= n0 <= n:
        raise ValueError("expected integer 1 <= N0 <= N")
    if any(type(x) not in (int,float) or not 0 <= x <= 1 for x in (tau,nu,c)):
        raise ValueError("invalid mechanism probability or threshold")
    if not 0 < c < 1 or type(seed) is not int:
        raise ValueError("expected a threshold in (0,1) and integer seed")
    rng = Random(seed)
    deck = list(range(n))
    new_identity = n
    top_size = _top_size(c,n0)
    old, old_top = set(deck[:n0]), set(deck[:top_size])
    seen = old.copy()
    exits = retention = 0
    for _ in range(observations-1):
        for _ in range(n):
            if rng.random() < tau:
                old_rank = rng.randrange(n)
                new_rank = rng.randrange(n)
                deck.insert(new_rank,deck.pop(old_rank))
            if rng.random() < nu:
                deck[rng.randrange(n)] = new_identity
                new_identity += 1
        current, current_top = set(deck[:n0]), set(deck[:top_size])
        exits += len(old-current)
        retention += len(old_top & current_top)
        seen.update(current)
        old, old_top = current, current_top
    return dict(N0=n0,N=n,distinct=len(seen),observations=observations,seed=seed,c=c,
                microsteps=steps,mean_flux=exits/(n0*(observations-1)),
                turnover_rate=(len(seen)-n0)/(n0*(observations-1)),
                inertia=retention/(top_size*(observations-1)) if top_size else None)


def _quantile(values, q):
    ordered = sorted(values)
    index = (len(ordered)-1)*q
    lower = math.floor(index)
    upper = math.ceil(index)
    return ordered[lower]+(ordered[upper]-ordered[lower])*(index-lower)


def _summary(values, reference):
    finite = [x for x in values if x is not None]
    if not finite:
        return dict(n=0,mean=None,bias=None,percentile_95=None,reference=reference)
    mean = fmean(finite)
    return dict(n=len(finite),mean=mean,bias=mean-reference if reference is not None else None,
                percentile_95=[_quantile(finite,.025),_quantile(finite,.975)],reference=reference)


def _eligible(fit):
    if fit.get("status") != "fitted":
        raise ValueError("bootstrap requires an admissible fitted null model")


def calibrate(fit,observations,candidates,*,replicates=30,seed=0,max_microsteps=20_000_000):
    """Choose Nsim by the S5.2 expected distinct count on explicit candidates."""
    _eligible(fit)
    candidates = list(candidates)
    if not candidates or any(type(n) is not int or not fit["N0"] <= n <= fit["N"] for n in candidates):
        raise ValueError("candidates must be integers between the fitted N0 and fitted N")
    candidates = sorted(set(candidates))
    _check_work(sum(candidates),observations,replicates,max_microsteps)
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    rng = Random(seed)
    seeds = [rng.getrandbits(64) for _ in range(replicates)]
    rows = []
    for n in candidates:
        estimates = [simulate(fit["N0"],n,fit["tau"],fit["nu"],observations,c=fit["c"],
                              seed=s,max_microsteps=max_microsteps)["distinct"] for s in seeds]
        avg = fmean(estimates)
        rows.append(dict(N=n,mean_distinct=avg,distance=abs(avg-fit["N"])))
    choice = min(rows,key=lambda row:(row["distance"],row["N"]))
    return dict(N_sim=choice["N"],candidates=rows,target_distinct=fit["N"],
                calibration_replicates=replicates,seed=seed,approximation="S5.2 explicit search")


def bootstrap(fit,observations,*,replicates=100,seed=0,n_sim=None,max_microsteps=20_000_000):
    """Aggregate S5.2 simulated measurements and refits, including failures."""
    _eligible(fit)
    if n_sim is None:
        n_sim = fit["N"]
    if type(n_sim) is not int or not fit["N0"] <= n_sim <= fit["N"]:
        raise ValueError("Nsim must be an integer between N0 and fitted N")
    steps = _check_work(n_sim,observations,replicates,max_microsteps)
    if type(seed) is not int:
        raise ValueError("seed must be an integer")
    rng = Random(seed)
    measures = ("mean_flux","turnover_rate","inertia")
    estimated = ("p","tau","nu")
    values = {key:[] for key in (*measures,*estimated)}
    rejected = {}
    valid = 0
    for _ in range(replicates):
        simulated = simulate(fit["N0"],n_sim,fit["tau"],fit["nu"],observations,c=fit["c"],
                             seed=rng.getrandbits(64),max_microsteps=max_microsteps)
        for key in measures:
            values[key].append(simulated[key])
        result = fit_model(simulated["N0"],simulated["distinct"],simulated["mean_flux"],
                           simulated["turnover_rate"],simulated["inertia"],c=fit["c"])
        # p is directly observed in every simulated ranking, including invalid refits.
        values["p"].append(result["p"])
        if result["status"] == "fitted":
            valid += 1
            for key in ("tau","nu"):
                values[key].append(result[key])
        else:
            reason = result["reason"]
            rejected[reason] = rejected.get(reason,0)+1
    reference = dict(fit["observed"],p=fit["p"],tau=fit["tau"],nu=fit["nu"])
    return dict(method="S5.2 finite-system parametric bootstrap",simulated_N=n_sim,N0=fit["N0"],
                observations=observations,replicates=replicates,seed=seed,microsteps=steps,
                valid_refits=valid,invalid_refits=replicates-valid,invalid_reasons=rejected,
                estimates={key:_summary(sample,reference[key]) for key,sample in values.items()})


def author_solver(n0,distinct,mean_flux,turnover_rate):
    """Compare the authors' bounded absolute-residual numerical convention.

    This opt-in comparison retains SciPy's bounded minimization defaults.
    A finite minimum can have a nonzero residual and need not be an admissible
    root. SciPy is required only when calling this function.
    """
    if type(n0) is not int or type(distinct) is not int or not 0 < n0 < distinct:
        raise ValueError("the author comparison requires an open list")
    if (type(mean_flux) not in (int,float) or type(turnover_rate) not in (int,float)
            or not 0 < turnover_rate <= mean_flux < 1):
        raise ValueError("strictly positive turnover and flux below one are required")
    from scipy.optimize import minimize_scalar

    p = n0/distinct
    rate = turnover_rate
    lower = p*rate
    if math.nextafter(lower, rate) >= rate:
        raise ValueError("the author comparison has no representable interior replacement rate")

    def tau_at(nu):
        # Keep the reference operation order unless its product loses precision.
        numerator = nu*(rate-nu)
        if numerator < sys.float_info.min:
            return nu*((rate-nu)/(nu-lower))
        return numerator/(nu-lower)

    def residual(nu):
        tau = tau_at(nu)
        return nu-math.log((p+(1-p)*math.exp(-tau))/(1-mean_flux))

    optimum = minimize_scalar(lambda nu:abs(residual(nu)),method="bounded",bounds=(lower,rate))
    nu = float(optimum.x)
    tau = tau_at(nu)
    signed = residual(nu)
    return dict(method="author_bounded_absolute_S45_residual",converged=bool(optimum.success),
                tau=tau,nu=nu,S45b_residual=signed,absolute_residual=abs(signed),
                in_probability_domain=0 <= tau <= 1 and 0 <= nu <= 1)
