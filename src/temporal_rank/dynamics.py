"""Empirical rank, occupancy, and membership changes on an annual calendar."""

from itertools import combinations

from .inputs import panel, pair_state


SOURCE = {
    "citation": "Iñiguez, Pineda, Gershenson and Barabási (2022), Dynamics of ranking",
    "doi": "10.1038/s41467-022-29256-x",
    "article": "https://doi.org/10.1038/s41467-022-29256-x",
    "supplement": "https://pmc.ncbi.nlm.nih.gov/articles/PMC8960905/",
}


def _display(value):
    return str(value) if value is not None else None


def _pair(group, first, second, years, a_values, b_values):
    annual, runs = [], []
    ordered = adjacent = switches = 0
    previous = None
    distinct = set()
    for year, a, b in zip(years, a_values, b_values, strict=True):
        state = pair_state(a, b)
        high = low = None
        if state == "positive_unequal":
            high, low = (first, second) if a > b else (second, first)
            state = "ordered"
            ordered += 1
            distinct.add(high)
            if previous is not None:
                adjacent += 1
                switches += previous != high
            if previous == high:
                runs[-1]["end_year"] = year
                runs[-1]["years"] += 1
            else:
                runs.append(dict(higher=high, lower=low, start_year=year, end_year=year, years=1))
        annual.append(dict(year=year, first_fraction=_display(a), second_fraction=_display(b),
                           status=state, higher=high, lower=low))
        previous = high
    return dict(group=group, first=first, second=second, years=annual,
                leader_runs=runs, ordered_years=ordered, adjacent_ordered_pairs=adjacent,
                switches=switches, C1=switches/adjacent if adjacent else None,
                both_directions=len(distinct) == 2)


def _group(name, series, years, top_k):
    variants = list(series)
    n = len(variants) if top_k is None else top_k
    if n > len(variants):
        raise ValueError(f"top_k exceeds the variant count for group {name!r}")
    full_years, observations, transitions = [], [], []
    occupants = [dict(rank=rank, changes=0, comparable_transitions=0) for rank in range(1, n+1)]
    ever, previous = set(), None

    for i, year in enumerate(years):
        values = {variant: series[variant][i] for variant in variants}
        missing = [variant for variant, value in values.items() if value is None]
        zero = [variant for variant, value in values.items() if value == 0]
        positive = [value for value in values.values() if value is not None and value > 0]
        tied = len(set(positive)) < len(positive)
        fraction_fields = {variant: _display(value) for variant, value in values.items()}
        current = None
        if missing or zero or tied:
            status = "missing" if missing else "zero" if zero else "tie"
        else:
            status = "ranked"
            full = sorted(variants, key=values.__getitem__, reverse=True)
            current = full[:n]
            ever.update(current)
            full_years.append(year)
        observations.append(dict(
            year=year, status=status, fractions=fraction_fields,
            missing_variants=missing, zero_variants=zero, positive_ties=tied,
            ranks=None if current is None else [dict(variant=v, rank=r, R_N0=r/n)
                                                for r, v in enumerate(current, 1)],
            distinct_ever_observed=len(ever), o_t=None if current is None else len(ever)/n,
        ))
        if i:
            transition = dict(from_year=year-1, to_year=year, status="unknown", positions=None,
                              displacement=None, entrants=None, exits=None, F_t=None)
            if previous is not None and current is not None:
                old = {variant: rank for rank, variant in enumerate(previous, 1)}
                new = {variant: rank for rank, variant in enumerate(current, 1)}
                entrants, exits = sorted(new.keys() - old.keys()), sorted(old.keys() - new.keys())
                positions = []
                for summary, prior, now in zip(occupants, previous, current, strict=True):
                    summary["comparable_transitions"] += 1
                    changed = prior != now
                    summary["changes"] += changed
                    positions.append(dict(rank=summary["rank"], previous=prior, current=now, changed=changed,
                                          prior_exited=prior not in new, current_entered=now not in old))
                transition.update(
                    status="observed", positions=positions, entrants=entrants, exits=exits,
                    F_t=len(exits)/n, displacement=[
                        dict(variant=variant, old_rank=old[variant], new_rank=new[variant],
                             change=new[variant]-old[variant])
                        for variant in sorted(old.keys() & new.keys())])
            transitions.append(transition)
        previous = current

    for row in occupants:
        denom = row["comparable_transitions"]
        row["C_R"] = row["changes"]/denom if denom else None
    return dict(group=name, variants=variants, N0=n, complete_years=len(full_years),
                years=observations, transitions=transitions, position_changes=occupants)


def analyze(records, *, endpoint, start_year=None, top_k=None):
    """Compare observed ranks on a calendar, with no fitted states or gap bridging.

    For each group the supplied in-window variants define its panel. Omitted
    entries are unknown. Top-k sublists are visible only on fully observed,
    positive, uniquely ranked years. Pair directions use only the two forms
    involved. Decimal strings in the output preserve the comparison precision.
    """
    if top_k is not None and (type(top_k) is not int or top_k < 1):
        raise ValueError("top_k must be a positive integer")
    years, groups = panel(records, start_year, endpoint)
    lists, pairs = [], []
    for group, series in groups.items():
        lists.append(_group(group, series, years, top_k))
        for first, second in combinations(series, 2):
            pairs.append(_pair(group, first, second, years, series[first], series[second]))
    return dict(method="dynamics", source=SOURCE.copy(), start_year=years.start, endpoint=years.stop-1,
                top_k=top_k, fraction_encoding="decimal_string", groups=lists, pairs=pairs)
