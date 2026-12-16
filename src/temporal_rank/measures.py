"""Empirical measures from Dynamics of ranking, SI S1, S3 and S5.3."""

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, MAX_EMAX, MIN_EMIN, localcontext
from fractions import Fraction


def _divide(numerator, denominator):
    return numerator/denominator if denominator else None


def options(c, lags, stride):
    if type(stride) is not int or stride < 1:
        raise ValueError("stride must be a positive integer")
    try:
        split = Decimal(str(c))
    except InvalidOperation as error:
        raise ValueError("c must be finite and strictly between zero and one") from error
    if not split.is_finite() or not 0 < split < 1:
        raise ValueError("c must be finite and strictly between zero and one")
    try:
        lags = tuple(lags)
    except TypeError as error:
        raise ValueError("lags must be an iterable of distinct positive integers") from error
    if not lags or any(type(lag) is not int or lag < 1 for lag in lags) or len(set(lags)) != len(lags):
        raise ValueError("lags must be an iterable of distinct positive integers")
    return Fraction(split), tuple(sorted(lags)), stride


def _fitness(snapshot, ordered):
    year = snapshot["year"]
    if ordered is None:
        return dict(year=year, status=snapshot["status"], top_score=None, items=None, pmf=None)
    scores = {name: Decimal(snapshot["fractions"][name]) for name in ordered}
    ordered_scores = list(scores.values())
    if ordered_scores[-1] <= 0 or any(a <= b for a, b in zip(ordered_scores, ordered_scores[1:])):
        raise ValueError("Ranked observation requires distinct, decreasing positive scores")
    top = scores[ordered[0]]
    counts = Counter(scores.values())
    peak = max(counts.values())

    def atom(score):
        # The common positive denominator makes exact score equality equivalent
        # to exact fitness equality, without expanding extreme exponents.
        with localcontext() as context:
            context.prec, context.Emin, context.Emax = 34, MIN_EMIN, MAX_EMAX
            display = str(score/top)
        return dict(fitness=display, exact_ratio=dict(score=str(score), top_score=str(top)))

    return dict(year=year, status="ranked", top_score=snapshot["fractions"][ordered[0]],
                items=[dict(variant=name, **atom(score)) for name, score in scores.items()],
                pmf=[dict(**atom(score), count=count, denominator=len(ordered),
                          P=count/len(ordered), P_over_Pmax=count/peak)
                     for score, count in sorted(counts.items())])


def _coverage(snapshots, n):
    orders, stretch_ids = [], []
    count = 0
    previous = None
    for year, snapshot in enumerate(snapshots, snapshots[0]["year"]):
        if year != snapshot["year"]:
            raise ValueError("Expected a consecutive original calendar")
        found = None
        if snapshot["status"] == "ranked":
            ranks = snapshot["ranks"]
            found = tuple(item["variant"] for item in ranks)
            if (len(found) != n or len(set(found)) != n
                    or [item["rank"] for item in ranks] != list(range(1, n+1))):
                raise ValueError("Ranked observation does not contain each position once")
            if previous is None:
                count += 1
        elif snapshot["ranks"] is not None:
            raise ValueError("Unknown observation supplies ranked positions")
        orders.append(found)
        stretch_ids.append(count if found is not None else None)
        previous = found
    return orders, stretch_ids


def _windows(orders, stretch_ids, slots, lag):
    pairs, endpoints = [], 0
    for left, right in zip(slots, slots[lag:]):
        a, b = orders[left], orders[right]
        if a is not None and b is not None:
            endpoints += 1
            if stretch_ids[left] == stretch_ids[right]:
                pairs.append((left, right, a, b))
    support = dict(possible_windows=max(0, len(slots)-lag), endpoint_supported_windows=endpoints,
                   gap_free_windows=len(pairs), excluded_gap_windows=endpoints-len(pairs))
    return pairs, support


def _flow(pairs, n, start):
    exited, entered, changed = [0]*n, [0]*n, [0]*n
    displacements = [Counter() for _ in range(n)]
    by_time = []
    for left, right, old, new in pairs:
        prior, following = set(old), {item: rank for rank, item in enumerate(new, 1)}
        gone = len(prior-following.keys())
        by_time.append(dict(from_year=start+left, to_year=start+right, exits=gone, F_t=gone/n))
        for i, (a, b) in enumerate(zip(old, new, strict=True)):
            destination = following.get(a, "outside")
            exited[i] += destination == "outside"
            entered[i] += b not in prior
            changed[i] += a != b
            displacements[i][destination] += 1
    k = len(pairs)
    total = sum(exited)
    flux = dict(mean=_divide(total, n*k), exits=total, denominator=n*k, transitions=k, by_time=by_time,
                by_rank=[dict(rank=i+1, exits=exited[i], entrants=entered[i], denominator=k,
                              F_minus=_divide(exited[i], k), F_plus=_divide(entered[i], k)) for i in range(n)])
    change = [dict(rank=i+1, changes=v, denominator=k, C_R=_divide(v, k)) for i, v in enumerate(changed)]
    displacement = [dict(origin_rank=i+1, denominator=k, destinations=[
        dict(rank=destination, count=count, probability=count/k)
        for destination, count in sorted(row.items(), key=lambda item: n+1 if item[0] == "outside" else item[0])
    ]) for i, row in enumerate(displacements)]
    return flux, change, displacement


def _turnover(orders, stretch_ids, slots, start, n):
    groups = defaultdict(list)
    ever, by_time = set(), []
    for index in slots:
        order = orders[index]
        if order is not None:
            ever.update(order)
            groups[stretch_ids[index]].append((index, order))
        by_time.append(dict(year=start+index, distinct=len(ever),
                            o_t=None if order is None else len(ever)/n))
    stretches = []
    for items in groups.values():
        members = set().union(*(order for _, order in items))
        extra, transitions = len(members)-n, len(items)-1
        stretches.append(dict(first_year=start+items[0][0], last_year=start+items[-1][0],
                              new_members=extra, transitions=transitions, denominator=n*transitions,
                              rate=_divide(extra, n*transitions)))
    extra = sum(row["new_members"] for row in stretches)
    denom = sum(row["denominator"] for row in stretches)
    return dict(distinct=len(ever), mean_rate=_divide(extra, denom), new_members_within_stretches=extra,
                denominator=denom, by_time=by_time, stretches=stretches)


def _regions(pairs, top_size, n, *, allow_empty):
    size = int(top_size)
    counts = {region: Counter(top=0, bottom=0, outside=0) for region in ("top", "bottom")}
    split = 0 < size < n
    if not split and not allow_empty:
        return dict(status="no_two_regions", top_size=size, effective_c=size/n, rows=None)
    for _, _, old, new in pairs:
        following = {item: "top" if i < size else "bottom" for i, item in enumerate(new)}
        for i, item in enumerate(old):
            counts["top" if i < size else "bottom"][following.get(item, "outside")] += 1
    rows = {}
    for region, row in counts.items():
        denominator = sum(row.values())
        rows[region] = dict(counts=dict(row), denominator=denominator,
                            probabilities={k: _divide(v, denominator) for k, v in row.items()})
    return dict(status="unsupported" if not pairs else "observed" if split else "empty_region",
                top_size=size, effective_c=size/n, rows=rows)


def from_group(group, *, c=.5, lags=(1,), stride=1):
    """Evaluate SI measures on an observed rank group's complete calendar.

    One lag unit is one stride step. The lag report includes both endpoint-only
    support and support with every intervening original annual ranking present.
    Primary transition measures use the latter. Subsampling starts at the first
    calendar year, including when its ranking is unresolved.
    """
    c, lags, stride = options(c, lags, stride)
    n, snapshots = group["N0"], group["years"]
    if type(n) is not int or n < 1 or not snapshots:
        raise ValueError("Expected a nonempty ranked panel with positive N0")
    start = snapshots[0]["year"]
    orders, stretch_ids = _coverage(snapshots, n)
    slots = range(0, len(snapshots), stride)
    adjacent, adjacent_support = _windows(orders, stretch_ids, slots, 1)
    flux, change, displacement = _flow(adjacent, n, start)
    if stride == 1:
        observed = [t for t in group["transitions"] if t["status"] == "observed"]
        if [(r["from_year"], r["to_year"], len(r["exits"])) for r in observed] != [
            (r["from_year"], r["to_year"], r["exits"]) for r in flux["by_time"]
        ]:
            raise ValueError("Adjacent membership transitions disagree with the annual ranks")
    observed_slots = [i for i in slots if orders[i] is not None]
    diversity = []
    for position in range(n):
        all_initial = len({orders[i][position] for i in observed_slots})
        excluding_t0 = len({orders[i][position] for i in observed_slots if i != 0})
        diversity.append(dict(rank=position+1, distinct=all_initial, numerator=all_initial,
                              denominator=len(observed_slots), d_R=_divide(all_initial, len(observed_slots)),
                              si_written=dict(distinct_excluding_t0=excluding_t0, T=len(slots),
                                              d_R=_divide(excluding_t0, len(slots)))))
    matrices, inertia = [], []
    for lag in lags:
        eligible, support = _windows(orders, stretch_ids, slots, lag)
        primary = _regions(eligible, c*n, n, allow_empty=False)
        inclusive = _regions(eligible, int(c*n)+1, n, allow_empty=n > 1)
        if n == 1:
            inclusive = dict(status="no_two_regions", top_size=None, effective_c=None, rows=None)
        top = primary["rows"]["top"] if primary["rows"] is not None else None
        lag_label = dict(lag=lag, lag_years=lag*stride)
        matrices.append(dict(**lag_label, support=support, c=float(c), **primary,
                             farranks_zero_based_inclusive=inclusive))
        inertia.append(dict(**lag_label, support=support, status=primary["status"],
                            counts=top["counts"]["top"] if top else None,
                            denominator=top["denominator"] if top else None,
                            value=top["probabilities"]["top"] if top else None))
    trajectory = []
    for i in observed_slots:
        trajectory.extend(dict(variant=v, year=start+i, rank=r, R_N0=r/n)
                          for r, v in enumerate(orders[i], 1))
    return dict(
        sampling=dict(origin_year=start, stride=stride, T=len(snapshots), T_eff=len(slots),
                      sampled_years=[start+i for i in slots], ranked_years=len(observed_slots),
                      adjacent_support=adjacent_support),
        fitness=[_fitness(snapshots[i], orders[i]) for i in slots], rank_trajectories=trajectory,
        flux=flux, turnover=_turnover(orders, stretch_ids, slots, start, n), change=change,
        diversity=dict(primary="Distinct occupants including t=0 per observed sampled year",
                       si_written="Distinct observed occupants excluding t=0 per scheduled sampled year",
                       by_rank=diversity),
        success_surprise=matrices, inertia=inertia,
        displacement=dict(lag=1, lag_years=stride, support=adjacent_support, by_rank=displacement))
