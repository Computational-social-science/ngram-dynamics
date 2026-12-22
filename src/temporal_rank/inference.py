"""Simultaneous rank sets for declared multinomial counts, never Viewer scores."""

from itertools import permutations
import math
import re

from .inputs import integer_year


def _holm(tests, alpha):
    running = 0.
    for i, test in enumerate(sorted(tests, key=lambda x: x["p_value"])):
        running = max(running, min(1., (len(tests)-i)*test["p_value"]))
        test.update(adjusted_p=running, rejected=running <= alpha)


def _count(value):
    if type(value) is int and value >= 0:
        return value
    if isinstance(value, str) and re.fullmatch(r"[0-9]+", value):
        return int(value)
    raise ValueError("Each count must be a nonnegative integer")


def _panel(records):
    years, names = {}, set()
    for row in records:
        if not isinstance(row, dict) or set(row) != {"year", "variant", "count"}:
            raise ValueError("Expected exactly year, variant and count, not frequencies")
        year, name = integer_year(row["year"]), row["variant"]
        scores = years.setdefault(year, {})
        if not isinstance(name, str) or not name.strip() or name in scores:
            raise ValueError("Blank or duplicate category in a year")
        scores[name] = _count(row["count"])
        names.add(name)
    if len(names) < 2 or any(set(y) != names for y in years.values()):
        raise ValueError("Need at least two categories, explicitly present in each supplied year")
    if any(sum(y.values()) > 2**53-1 for y in years.values()):
        raise ValueError("Count total exceeds the exact integer range of the numerical backend")
    return sorted(names), sorted(years.items())


def _events(annual):
    """Return edge certificates, splitting at missing years or all-zero panels."""
    edges, windows = [], []
    previous = None
    common = set()
    for row in annual:
        year, leaders = row["year"], set(row["leader_set"])
        if not row["total"]:
            previous = None
            continue
        if previous is None or previous["year"] != year - 1:
            common = leaders.copy()
            windows.append(dict(start_year=year, end_year=year, possible_first_change_years=[],
                                constant_leader_possible=True))
        else:
            prior = set(previous["leader_set"])
            verdict = ("change" if prior.isdisjoint(leaders) else
                       "stable" if prior == leaders and len(leaders) == 1 else "unresolved")
            edges.append(dict(from_year=year-1, to_year=year, status=verdict))
            window = windows[-1]
            window["end_year"] = year
            if common and (len(leaders) > 1 or leaders != common):
                window["possible_first_change_years"].append(year)
            common &= leaders
            window["constant_leader_possible"] = bool(common)
        previous = row
    return edges, windows


def rank_confidence(records, *, sampling, alpha=0.05):
    """One panel with an explicit iid multinomial sampling declaration.

    Each year contains mutually exclusive category counts on common trials.
    Use independent units within each year. Holm covers all directional tests
    in this call across all years and does not require independence across tests.
    """
    if sampling != "iid_multinomial":
        raise ValueError("Confirm iid_multinomial sampling within years")
    if type(alpha) not in (int, float) or not math.isfinite(alpha) or not 0 < alpha < 1:
        raise ValueError("Expected 0 < alpha < 1")
    names, panel = _panel(records)
    from scipy.stats import binomtest

    tests, annual = [], []
    for year, counts in panel:
        yearly = []
        for a, b in permutations(names, 2):
            n = counts[a] + counts[b]
            p = float(binomtest(counts[a], n, .5, alternative="greater").pvalue) if n else 1.
            if not 0 <= p <= 1:
                raise ValueError("Invalid binomial tail")
            yearly.append(dict(higher=a, lower=b, pair_count=n, p_value=p))
        tests.extend(yearly)
        annual.append(dict(year=year, counts=counts, total=sum(counts.values()), tests=yearly))
    _holm(tests, alpha)
    for row in annual:
        above = dict.fromkeys(names, 0)
        below = dict.fromkeys(names, 0)
        for t in row["tests"]:
            if t["rejected"]:
                above[t["lower"]] += 1
                below[t["higher"]] += 1
        row["rank_sets"] = {v: [1+above[v], len(names)-below[v]] for v in names}
        row["leader_set"] = [v for v in names if not above[v]]
        row["status"] = ("zero_total" if not row["total"] else
                         "identified" if len(row["leader_set"]) == 1 else "unresolved")
    edges, windows = _events(annual)
    return dict(method="one-sided conditional binomial tests with Holm FWER control",
                sampling=sampling, alpha=alpha, hypotheses=len(tests), variants=names, years=annual,
                transitions=edges, first_change_sets=windows,
                scope="all directed pairs and supplied years in this call, rank sets include their endpoints")
