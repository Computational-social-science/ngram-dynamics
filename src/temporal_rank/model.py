"""Optional SI S4–S5 model diagnostics for regularly observed ranking lists.

The empirical rank measures and the model diagnostics are separate. The
paper's asymptotic formulas do not identify a real mechanism in a small list.
"""

from fractions import Fraction
import math


DOI = "10.1038/s41467-022-29256-x"


def _finite_unit(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
        raise ValueError(f"{name} must be a finite number in [0, 1]")


def _top_size(c, n0):
    return math.floor(Fraction(str(c))*n0)


def _flux(p, tau, nu):
    return -math.expm1(-nu) - math.exp(-nu)*(1-p)*math.expm1(-tau)


def _inertia(p, tau, nu, c, lag=1):
    return math.exp(-nu*lag)*(c*p + (1-c*p)*math.exp(-tau*lag))


def _long_run_turnover(p, tau, nu):
    if nu == 0:
        return 0.0
    return nu*(nu+tau)/(nu+p*tau)


def _turnover(p, tau, nu, lag):
    # S38, including its no-dynamics limit.
    rate = nu+p*tau
    if rate == 0:
        return 1.0
    return (1+nu*lag)*(1 - (1-p)*tau/rate*math.expm1(-rate*lag))


def _closed_tau(inertia, threshold):
    if inertia <= threshold:
        return None, "inertia_outside_S46_domain"
    tau = -math.log((inertia-threshold)/(1-threshold))
    if not 0 <= tau <= 1:
        return tau, "tau_outside_probability_domain"
    return tau, None


def _open_fit(p, flux, rate):
    # Invert S40 as a quadratic for nu at a given tau. The two expressions
    # below give the same positive root and avoid subtracting near equals.
    def nu_for(tau):
        d = tau-rate
        discriminant = math.sqrt(d*d+4*p*rate*tau)
        return (discriminant-d)/2 if d < 0 else (2*p*rate*tau)/(discriminant+d)

    def mismatch(tau):
        return _flux(p,tau,nu_for(tau))-flux

    lo, hi = 0.0, 1.0
    f_lo, f_hi = mismatch(lo), mismatch(hi)
    if abs(f_lo) <= 1e-14:
        return lo, nu_for(lo)
    if abs(f_hi) <= 1e-14:
        return hi, nu_for(hi)
    if f_lo > 0 or f_hi < 0:
        return None
    for _ in range(70):
        mid = (lo+hi)/2
        if mismatch(mid) < 0:
            lo = mid
        else:
            hi = mid
    tau = (lo+hi)/2
    return tau, nu_for(tau)


def fit_model(n0, distinct, mean_flux, turnover_rate, inertia, *, c=.5):
    """Fit Eqs. S45 or S46 and retain incompatible summaries explicitly.

    For a closed list S46 uses the requested continuous threshold c. The
    realized threshold floor(c*N0)/N0 is also evaluated because empirical
    inertia uses that integer-size top subset. Rates exceeding the paper's
    probability domain remain indeterminate.
    """
    if type(n0) is not int or type(distinct) is not int or not 1 <= n0 <= distinct:
        raise ValueError("expected integer 1 <= N0 <= N")
    for value, label in [(mean_flux,"mean flux"),(turnover_rate,"turnover rate"),(c,"threshold")]:
        _finite_unit(value,label)
    if inertia is not None:
        _finite_unit(inertia,"inertia")
    if not 0 < c < 1:
        raise ValueError("the top threshold must lie strictly between zero and one")
    p = n0/distinct
    top_size = _top_size(c,n0)
    observed = dict(mean_flux=mean_flux,turnover_rate=turnover_rate,inertia=inertia)
    branch = "closed" if n0 == distinct else "open"
    result = dict(status="indeterminate",branch=branch,reason=None,N0=n0,N=distinct,p=p,
                  c=c,c_effective=top_size/n0,top_size=top_size,observed=observed,
                  tau=None,nu=None,predicted=None,residuals=None,weights=None,regime=None,rescaled=None,
                  approximation=dict(source_doi=DOI,sections="SI S4–S5",
                                     fit_equation="S46" if branch=="closed" else "S45",
                                     large_n=True,turnover_large_t=True,
                                     interpretation="Generative null-model diagnostics"))
    if branch == "closed":
        if mean_flux != 0 or turnover_rate != 0:
            return dict(result,reason="closed_list_has_flux_or_turnover")
        if top_size < 1 or inertia is None:
            return dict(result,reason="closed_list_has_no_measured_top_inertia")
        tau, invalid = _closed_tau(inertia,c)
        tau_eff, invalid_eff = _closed_tau(inertia,top_size/n0)
        result["threshold_sensitivity"] = dict(
            c_effective=top_size/n0, tau=tau_eff if invalid_eff is None else None,
            tau_unclipped=tau_eff, reason=invalid_eff)
        if invalid:
            return dict(result,reason=invalid,tau_unclipped=tau)
        nu = 0.0
    else:
        if mean_flux == 0 or turnover_rate == 0 or turnover_rate > mean_flux + 1e-14:
            return dict(result,reason="inconsistent_open_flux_and_turnover")
        solution = _open_fit(p,mean_flux,turnover_rate)
        if solution is None:
            return dict(result,reason="no_S45_root_in_probability_domain")
        tau, nu = solution
        rescaled_tau = tau/(p*(1-p)*turnover_rate)
        rescaled_nu = (nu-p*turnover_rate)/turnover_rate
        result["rescaled"] = dict(tau_r=rescaled_tau,nu_r=rescaled_nu,
                                  universal_curve_difference=rescaled_tau*rescaled_nu-1)
    predicted = dict(mean_flux=_flux(p,tau,nu),turnover_rate=_long_run_turnover(p,tau,nu),
                     inertia=_inertia(p,tau,nu,c))
    if top_size:
        predicted["inertia_effective_threshold"] = _inertia(p,tau,nu,top_size/n0)
    residuals = {k:predicted[k]-v for k,v in observed.items() if v is not None}
    fit_fields = ("mean_flux","turnover_rate") if branch == "open" else ("inertia",)
    if any(abs(residuals[key]) > 1e-10 for key in fit_fields):
        return dict(result,reason="fit_equation_residual",residuals=residuals)
    weights = dict(levy=-math.exp(-nu)*math.expm1(-tau),diffusion=math.exp(-nu-tau),
                   replacement=-math.expm1(-nu))
    modes = [name for name,value in weights.items() if math.isclose(value,max(weights.values()),abs_tol=1e-12)]
    return dict(result,status="fitted",tau=tau,nu=nu,predicted=predicted,residuals=residuals,
                weights=weights,regime=modes[0] if len(modes)==1 else "tie")


def from_group(group, *, c=.5):
    """Compute S1–S3 summaries from a complete annual dynamical group."""
    rows, steps = group["years"], group["transitions"]
    n0 = group["N0"]
    if (len(rows)<2 or len(steps)!=len(rows)-1 or any(r["status"]!="ranked" for r in rows)
            or any(b["year"]!=a["year"]+1 for a,b in zip(rows,rows[1:]))
            or any(t["status"]!="observed" or (t["from_year"],t["to_year"])!=(a["year"],b["year"])
                   for t,a,b in zip(steps,rows,rows[1:]))):
        return dict(status="indeterminate",reason="requires_gap_free_regular_observations")
    lists = [[entry["variant"] for entry in r["ranks"]] for r in rows]
    if any(len(values)!=n0 or len(set(values))!=n0 for values in lists):
        raise ValueError("inconsistent rank-list length or duplicate members")
    distinct = len(set().union(*map(set,lists)))
    _finite_unit(c,"threshold")
    top_size = _top_size(c,n0)
    tops = [set(values[:top_size]) for values in lists]
    inertia = (sum(len(a&b) for a,b in zip(tops,tops[1:]))/((len(rows)-1)*top_size)
               if top_size else None)
    return fit_model(n0,distinct,math.fsum(t["F_t"] for t in steps)/len(steps),
                     (distinct/n0-1)/len(steps),inertia,c=c)


def subsample(fit,k,*,intervals=1):
    """Return S53 effective parameters with S27, S38 and S43 predictions.

    These equations describe a model under slower observation. They do not
    refit input rankings or infer a new observed system size.
    """
    if type(k) is not int or k < 1 or type(intervals) is not int or intervals < 1:
        raise ValueError("k and intervals must be positive integers")
    if fit["status"] != "fitted":
        return dict(status="indeterminate",reason="original_fit_indeterminate")
    p, c = fit["p"], fit["c"]
    tau = 1-(1-fit["tau"])**k
    nu = 1-(1-fit["nu"])**k
    turnover = _turnover(p,tau,nu,intervals)
    return dict(status="predicted",approximation="S53",k=k,intervals=intervals,tau=tau,nu=nu,
                mean_flux=_flux(p,tau,nu),turnover=turnover,
                turnover_rate=(turnover-1)/intervals,inertia=_inertia(p,tau,nu,c))


def finite_transition(n,tau,nu,*,lag=1):
    """Return the finite-N S4–S7 transition matrix for an original element.

    Row R-1 is the starting rank R. Column X-1 is destination rank X after
    lag observations, each comprising N microsteps. Replacement has no
    destination column. The missing row probability is replacement mass.
    Movement and replacement are independent updates within each microstep.
    """
    if type(n) is not int or n < 1 or type(lag) is not int or lag < 0:
        raise ValueError("expected positive N and nonnegative integer lag")
    _finite_unit(tau,"tau")
    _finite_unit(nu,"nu")
    survive = 1-nu/n
    base = []
    for r in range(1,n+1):
        row = [tau/(n*n)]*n
        row[r-1] += (1-tau)+tau*((r-1)**2+(n-r)**2)/(n*n)
        if r>1:
            row[r-2] += tau*(r-1)*(n-r+1)/(n*n)
        if r<n:
            row[r] += tau*r*(n-r)/(n*n)
        base.append([survive*v for v in row])
    powered = [[float(i == j) for j in range(n)] for i in range(n)]

    def multiply(a,b):
        return [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]

    steps = n*lag
    while steps:
        if steps % 2:
            powered = multiply(powered,base)
        steps //= 2
        if steps:
            base = multiply(base,base)
    return powered
