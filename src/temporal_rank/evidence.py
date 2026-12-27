"""Annual comparisons on explicit support, independent of the strict SI report."""

from collections import Counter
from decimal import Context, Decimal, MAX_EMAX, MIN_EMIN, localcontext

from .inputs import fraction

_CONTEXT = Context(prec=34, Emin=MIN_EMIN, Emax=MAX_EMAX)
_POLICIES = ("positive_only", "include_returned_zero")


def error_budget(value):
    """Limit input precision so exact 1 +/- delta cannot allocate unbounded digits."""
    if value is None:
        return None
    delta = fraction(value)
    if delta is None or delta >= 1 or delta.as_tuple().exponent < -1000:
        raise ValueError("relative_error must be in [0, 1) with at most 1000 decimal places")
    return delta if delta else Decimal(0)


def _distance(a, b):
    """Signed natural log and unsigned break-even perturbation as decimal strings."""
    if a is None or b is None or not (a and b):
        return dict(ratio=None, log_ratio=None, break_even=None)
    with localcontext(_CONTEXT):
        gap = a - b
        # Guard cancellation when the displayed ratio rounds to one.
        # ln(1+x) = x + O(x^2) below the display precision.
        if abs(gap) < b * Decimal("1e-35"):
            log = gap / b
        else:
            with localcontext() as ctx:
                ctx.prec += 5 + max(0, b.adjusted() - gap.adjusted())
                log = (a / b).ln()
        return dict(ratio=str(a / b), log_ratio=str(+log), break_even=str(abs(gap) / (a + b)))


def _summary(rows, key, status):
    states = [r[key] for r in rows]
    valid = [(a, b) for a, b in zip(states, states[1:]) if a is not None and b is not None]
    changes = sum(a != b for a, b in valid)
    return dict(resolved_years=sum(s is not None for s in states),
                status_counts=dict(Counter(r[status] for r in rows)),
                comparable_adjacent_transitions=len(valid), adjacent_changes=changes,
                change_rate=changes / len(valid) if valid else None)


def _advance(costs, choices, minimize):
    """One state per possible leader. A shared year has one assignment on both edges."""
    if not costs:
        return dict.fromkeys(choices, 0)
    best = min if minimize else max
    ordered = sorted(costs, key=costs.get, reverse=not minimize)[:2]
    result = {}
    for name in choices:
        options = [costs[name]] if name in costs else []
        options.extend(costs[k] + 1 for k in ordered if k != name)
        result[name] = best(options)
    return result


def _bounds(rows):
    low, high = {}, {}
    lower = upper = 0
    for row in rows:
        choices = row["possible_strict_leaders"]
        if not choices:
            if low:
                lower += min(low.values())
                upper += max(high.values())
            low, high = {}, {}
        else:
            low = _advance(low, choices, True)
            high = _advance(high, choices, False)
    return dict(min_changes=lower + min(low.values(), default=0),
                max_changes=upper + max(high.values(), default=0),
                guaranteed_leader_years=sum(row["guaranteed_leader"] is True for row in rows))


def _sensitivity(row, ordered, values, delta):
    row.update(guaranteed_leader=None, possible_strict_leaders=[])
    if row["leader"] is None:
        return
    # Compare endpoints directly, never a rounded ratio against the error budget.
    with localcontext(_CONTEXT) as ctx:
        ctx.prec = max(len(v.as_tuple().digits) for v in values.values()) + 3 - delta.as_tuple().exponent
        leader = ordered[0]
        lower = values[leader] * (1 - delta)
        rivals = [(v, values[v] * (1 + delta)) for v in ordered[1:]]
        row.update(guaranteed_leader=all(upper < lower for _, upper in rivals),
                   possible_strict_leaders=[leader] + [v for v, upper in rivals if upper > lower])


def _year(year, values, ordered, k, policy, delta):
    block = "missing" if len(ordered) != len(values) else None
    if not block and policy == "positive_only" and values[ordered[-1]] == 0:
        block = "zero"
    if block:
        full = leader = members = block
    else:
        full = "resolved" if len(set(values.values())) == len(values) else "tie"
        leader = "resolved" if len(ordered) == 1 or values[ordered[0]] > values[ordered[1]] else "top_tie"
        members = "resolved" if k == len(ordered) or values[ordered[k-1]] > values[ordered[k]] else "boundary_tie"
    row = dict(year=year, full_status=full, leader_status=leader, membership_status=members,
               full_order=ordered if full == "resolved" else None,
               leader=ordered[0] if leader == "resolved" else None,
               members=sorted(ordered[:k]) if members == "resolved" else None)
    if delta is not None:
        _sensitivity(row, ordered, values, delta)
    return row


def group_evidence(years, series, k, delta):
    by_policy = {name: [] for name in _POLICIES}
    for i, year in enumerate(years):
        values = {v: seq[i] for v, seq in series.items()}
        ordered = sorted((v for v in values if values[v] is not None), key=values.get, reverse=True)
        contrast = None
        if len(ordered) == len(values) and len(ordered) >= 2:
            contrast = _distance(values[ordered[0]], values[ordered[1]])
        for name, rows in by_policy.items():
            row = _year(year, values, ordered, k, name, delta)
            row["top_two"] = dict(contrast) if contrast and row["leader"] is not None else None
            rows.append(row)
    result = dict(calendar_years=len(years), possible_adjacent_transitions=len(years) - 1, top_k=k)
    for name, rows in by_policy.items():
        result[name] = dict(years=rows, full_order=_summary(rows, "full_order", "full_status"),
                            leader=_summary(rows, "leader", "leader_status"),
                            membership=_summary(rows, "members", "membership_status"))
        if delta is not None:
            result[name]["leader_sensitivity"] = _bounds(rows)
    return result


def pair_evidence(pair, first, second, delta):
    rows = []
    for record, a, b in zip(pair["years"], first, second, strict=True):
        high = record["higher"]
        if record["status"] == "one_zero":
            high = pair["first"] if a else pair["second"]
        row = dict(year=record["year"], positive_only=record["higher"], include_returned_zero=high,
                   positive_status=record["status"],
                   numeric_status="ordered" if high is not None else record["status"], **_distance(a, b))
        if delta is not None:
            values = {pair["first"]: a, pair["second"]: b}
            temp = dict(leader=record["higher"])
            _sensitivity(temp, sorted(values, key=values.get, reverse=True) if high else [], values, delta)
            row["guaranteed_positive_direction"] = temp["guaranteed_leader"]
        rows.append(row)
    return dict(years=rows, possible_adjacent_transitions=len(rows)-1,
                positive_only=_summary(rows, "positive_only", "positive_status"),
                include_returned_zero=_summary(rows, "include_returned_zero", "numeric_status"),
                positive_log_years=sum(r["log_ratio"] is not None for r in rows))
