"""Validate annual inputs and report pairwise state estimates and rank evidence."""

from collections import defaultdict
from decimal import localcontext
from itertools import combinations
import math
import sys

from .area import _FREQUENCY_CONTEXT, _integrate_decimal
from .dynamics import analyze as _analyze
from .inputs import _panel, panel, pair_state, parse_roster
from .measures import from_group


def turning_years(records, *, start_year, endpoint, roster=None, normalization="NFC"):
    """Date both directions in each two-variant group on a closed calendar."""
    from .turning import PERSISTENCE, classify_pair, summarize_takeovers

    declared, relations = parse_roster(roster, normalization)
    years, groups = _panel(records, start_year, endpoint, declared, normalization)
    results = []
    for group, forms in groups.items():
        if len(forms) != 2:
            qualifier = "declared" if declared else "in-window"
            raise ValueError(f"Expected two {qualifier} variants in {group!r}")
        terms = tuple(forms)
        a, b = terms
        states = {year: classify_pair(x, y, terms)
                  for year, x, y in zip(years, forms[a], forms[b], strict=True)}
        results.append(dict(group=group, terms=list(terms), directions={
            term: summarize_takeovers(states, start_year=years.start, end_year=years.stop - 1,
                                      terms=terms, leader=term) for term in terms}))
        if group in relations:
            results[-1]["relation"] = relations[group]
    report = dict(schema="turning-years/1", years=[years.start, years.stop - 1],
                  persistence_years=PERSISTENCE, groups=results)
    if normalization != "NFC":
        report["normalization"] = normalization
    return report


def analyze(records, *, endpoint, start_year=None, top_k=None, c=.5, lags=(1,), stride=1,
            pairs="all", rank_evidence=False, relative_error=None, roster=None, normalization="NFC"):
    """Compare observed ranks and compute the empirical SI measures by group.

    pairs accepts "all", "none", or oriented (group, first, second) triples.
    rank_evidence adds annual full-order, unique-leader and set comparisons.
    relative_error enables that report with deterministic perturbation bounds.
    roster fixes raw candidate identities in each group. Unrecorded cells remain unknown.
    normalization rejects NFC-equivalent raw aliases by default without changing labels.
    """
    result = _analyze(records, endpoint=endpoint, start_year=start_year, top_k=top_k,
                      pairs=pairs, rank_evidence=rank_evidence, relative_error=relative_error,
                      roster=roster, normalization=normalization)
    lags = tuple(lags) if hasattr(lags, "__iter__") else lags
    for group in result["groups"]:
        group["comparability"] = dict(status="unknown", basis="scores_only")
        group["measures"] = from_group(group, c=c, lags=lags, stride=stride)
    result["measure_scope"] = "Dynamics of ranking SI §§S1, S3.1–S3.6 and S5.3"
    if normalization != "NFC":
        result["normalization"] = normalization
    return result


def _numeric(exact):
    if exact is None:
        return None
    converted = float(exact)
    if exact > 0 and converted == 0:
        raise ValueError(f"Positive frequency underflows the numerical model: {exact!r}")
    return converted


def _estimate(core, group, variants, series, exact_series, years):
    first, second = variants
    lhs, rhs = (series[variant] for variant in variants)
    exact_lhs, exact_rhs = (exact_series[variant] for variant in variants)
    exact_pairs = list(zip(exact_lhs, exact_rhs, strict=True))
    observations = [pair_state(a, b) for a, b in exact_pairs]
    response = core.log_ratio(lhs, rhs)
    # For well-separated values retain the existing numerical fit. A relative
    # gap below sqrt(epsilon) can lose over half the significant bits in a
    # difference of rounded levels. Adjacent subnormal levels need an ulp floor.
    relative_gap = math.sqrt(sys.float_info.epsilon)
    with localcontext(_FREQUENCY_CONTEXT):
        for i, ((a, b), status) in enumerate(zip(exact_pairs, observations, strict=True)):
            if status == "positive_unequal" and math.isclose(
                    lhs[i], rhs[i], rel_tol=relative_gap, abs_tol=math.ulp(0.)):
                response[i] = math.log1p(float((a-b)/b))
    result, fit_status = core.fit(response)
    trajectory = []
    estimates = [None] * len(years)
    if result is not None:
        means, variances = core.states(result)
        estimates = list(zip(means, variances, strict=True))
    for year, a, b, exact, observed, est in zip(years, lhs, rhs, exact_pairs, observations, estimates, strict=True):
        high = low = mean = se = bounds = p = None
        rank_status = observed
        if est is not None:
            mean, variance = map(float, est)
            if math.isfinite(mean) and math.isfinite(variance) and variance >= 0:
                se = math.sqrt(variance)
                lower, upper, direction = core.interval(mean, se)
                bounds = [float(lower), float(upper)]
                if observed in ("positive_unequal", "positive_tie"):
                    p = float(core.pvalue(mean, se))
                    if direction:
                        high, low = (first, second) if direction > 0 else (second, first)
                        rank_status = "ordered"
                    else:
                        rank_status = "interval_includes_zero" if se > 0 else "degenerate_uncertainty"
            else:
                mean = None
                if observed in ("positive_unequal", "positive_tie"):
                    rank_status = "invalid_state_estimate"
        elif observed in ("positive_unequal", "positive_tie"):
            rank_status = fit_status
        observed_high = observed_low = None
        if observed == "positive_unequal":
            observed_high, observed_low = (first, second) if exact[0] > exact[1] else (second, first)
        trajectory.append(dict(year=year, frequencies={first: a, second: b},
                               fractions={form: str(value) if value is not None else None
                                          for form, value in zip(variants, exact, strict=True)},
                               observation=observed, observed_higher=observed_high,
                               observed_lower=observed_low, log_ratio=mean, standard_error=se,
                               confidence_95=bounds, higher=high, lower=low,
                               status=rank_status, p_value=p))
    endpoint = trajectory[-1]
    return dict(group=group, first=first, second=second, fit_status=fit_status,
                supported_years=sum(o.startswith("positive") for o in observations),
                years=trajectory, endpoint=dict(endpoint), area=_integrate_decimal(years, exact_lhs, exact_rhs))


def _without_cycles(rows):
    """Withhold each supported edge for which a directed return path exists."""
    graphs = defaultdict(lambda: defaultdict(set))
    for group, row in rows:
        if row["higher"] is not None:
            graphs[group][row["higher"]].add(row["lower"])

    def reachable(graph, source, target):
        visited, frontier = set(), [source]
        while frontier:
            node = frontier.pop()
            if node == target:
                return True
            if node not in visited:
                visited.add(node)
                frontier.extend(graph.get(node, ()))
        return False

    rejected = [(group, row) for group, row in rows
                if row["higher"] is not None and reachable(graphs[group], row["lower"], row["higher"])]
    for _, row in rejected:
        row.update(higher=None, lower=None, status="cycle_withheld")
    return len(rejected)


def fit_trend(records, *, endpoint, start_year=None, alpha=0.05):
    """Fit local linear trends to pairwise log ratios through an inclusive endpoint.

    Records have group, year, variant and frequency fields. Blank or None
    frequencies remain missing. Returned zeros are kept as observations but do
    not supply a log ratio. Observations after the endpoint and before the start
    do not enter the fit or hypothesis family. Each group can supply any number
    of variants. Results give pointwise state evidence and separately report the
    endpoint call after Benjamini–Yekutieli correction over all supplied pairs.
    """
    from . import core

    if type(alpha) not in (int, float) or not 0 < alpha < 1:
        raise ValueError("alpha must be a finite number between zero and one")
    years, groups = panel(records, start_year, endpoint)
    results = []
    for group, forms in groups.items():
        series = {variant: [_numeric(value) for value in values] for variant, values in forms.items()}
        for variants in combinations(series, 2):
            results.append(_estimate(core, group, variants, series, forms, years))

    historical = defaultdict(list)
    for row in results:
        for annual in row["years"]:
            historical[annual["year"]].append((row["group"], annual))
    cycle_year_edges = sum(_without_cycles(at_year) for at_year in historical.values())

    p_values = [row["endpoint"]["p_value"] if row["endpoint"]["p_value"] is not None else 1.0
                for row in results]
    if p_values:
        rejected, adjusted = core.adjust(p_values, alpha)
        for row, reject, p_adj in zip(results, rejected, adjusted, strict=True):
            end = row["endpoint"]
            end["adjusted_p_value"] = float(p_adj) if end["p_value"] is not None else None
            end["passes_by"] = bool(reject)
            if end["higher"] is not None and not reject:
                end.update(higher=None, lower=None, status="by_not_rejected")
    cycle_endpoint_edges = _without_cycles([(row["group"], row["endpoint"]) for row in results])
    return dict(method="local linear trend on paired log frequency ratios",
                start_year=years.start, endpoint=years.stop-1, confidence_level=0.95,
                historical_scope="Retrospective smoothed estimates conditional on data through the endpoint",
                orientation_fields=dict(observed="observed_higher and observed_lower compare raw fractions",
                                        model="higher and lower use the conditional smoothed log-ratio interval"),
                endpoint_adjustment=dict(method="Benjamini–Yekutieli", alpha=alpha, hypotheses=len(results),
                                         unavailable_p_values_count_as_one=True),
                cycle_withheld=dict(annual_edges=cycle_year_edges, endpoint_edges=cycle_endpoint_edges),
                groups=[dict(group=group, variants=list(forms)) for group, forms in groups.items()],
                pairs=results)
