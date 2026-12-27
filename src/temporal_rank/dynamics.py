"""Empirical rank, occupancy, and membership changes on an annual calendar."""

from collections.abc import Mapping
from decimal import Context, Decimal, Inexact, MAX_EMAX, MIN_EMIN
from fractions import Fraction
from itertools import combinations, pairwise

from .inputs import _panel, fraction, pair_state, parse_roster
from .evidence import error_budget, group_evidence, pair_evidence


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


def _crossing_snapshot(snapshot, variants, variant):
    if not isinstance(snapshot, dict) or type(snapshot.get("year")) is not int:
        raise ValueError("Expected integer years in the annual rank ledger")
    year = snapshot["year"]
    status = snapshot.get("status")
    ranks = snapshot.get("ranks")
    if status != "ranked":
        if status not in ("missing", "zero", "tie") or "ranks" not in snapshot or ranks is not None:
            raise ValueError(f"Invalid unknown rank observation in {year}")
        return year, None, None

    if not isinstance(ranks, list) or len(ranks) != len(variants):
        raise ValueError(f"Expected complete ranked positions in {year}")
    positions = {}
    for number, row in enumerate(ranks, 1):
        name = row.get("variant") if isinstance(row, dict) else None
        if not isinstance(name, str) or name not in variants or name in positions:
            raise ValueError(f"Invalid variant in ranked positions in {year}")
        if type(row.get("rank")) is not int or row["rank"] != number:
            raise ValueError(f"Invalid ordinal in ranked positions in {year}")
        positions[name] = number
    rank = positions[variant]
    return year, rank, {name for name, position in positions.items() if position < rank}


def rank_crossings(group, *, variant):
    """Identify changes in who ranks strictly above a form on adjacent years.

    Pass a full group from ``analyze``. Exact spellings are preserved, and the two
    crossing lists are sorted by spelling. Change is the new rank minus the old
    rank. For an unknown transition, either independently observed endpoint
    rank remains available and the crossing quantities are None.
    """
    if not isinstance(group, dict):
        raise ValueError("Expected a group from analyze")
    variants = group.get("variants")
    if not isinstance(variants, list) or not variants or any(not isinstance(v, str) for v in variants):
        raise ValueError("Expected a nonempty variant list")
    roster = set(variants)
    if len(roster) != len(variants):
        raise ValueError("Expected unique variants in the rank ledger")
    if type(group.get("N0")) is not int or group["N0"] != len(roster):
        raise ValueError("Rank crossings require a full group without top-k truncation")
    if not isinstance(variant, str) or variant not in roster:
        raise ValueError(f"Unknown variant: {variant!r}")
    snapshots = group.get("years")
    if not isinstance(snapshots, list) or not snapshots:
        raise ValueError("Expected a nonempty annual rank ledger")
    annual = [_crossing_snapshot(snapshot, roster, variant) for snapshot in snapshots]

    result = []
    for (before, rank_before, old), (after, rank_after, new) in zip(annual, annual[1:]):
        if after != before + 1:
            raise ValueError("Expected a consecutive annual calendar")
        row = dict(from_year=before, to_year=after, status="unknown",
                   rank_before=rank_before, rank_after=rank_after, change=None,
                   newly_above=None, no_longer_above=None, gross_crossings=None, offsetting_pairs=None)
        if old is not None and new is not None:
            entered, left = sorted(new - old), sorted(old - new)
            row.update(status="observed", change=rank_after - rank_before,
                       newly_above=entered, no_longer_above=left,
                       gross_crossings=len(entered) + len(left),
                       offsetting_pairs=min(len(entered), len(left)))
        result.append(row)
    return result

def _sorting_panel(group):
    if not isinstance(group, Mapping):
        raise ValueError("Expected a group from analyze")
    variants = group.get("variants")
    if (not isinstance(variants, list) or not variants
            or any(not isinstance(label, str) or not label.strip() for label in variants)):
        raise ValueError("Expected a nonempty variant list")
    roster = set(variants)
    if len(roster) != len(variants):
        raise ValueError("Expected unique variants in the fraction ledger")
    if type(group.get("N0")) is not int or group["N0"] != len(roster):
        raise ValueError("Sorting loss requires a full group without top-k truncation")
    years = group.get("years")
    if not isinstance(years, list) or not years:
        raise ValueError("Expected a nonempty annual fraction ledger")
    return variants, roster, years


def _sorting_snapshot(snapshot, variants, roster):
    if not isinstance(snapshot, Mapping) or type(snapshot.get("year")) is not int:
        raise ValueError("Expected integer years in the annual fraction ledger")
    shares = snapshot.get("fractions")
    year = snapshot["year"]
    if not isinstance(shares, Mapping) or shares.keys() != roster:
        raise ValueError(f"Fraction keys do not match the exact roster in {year}")
    values = [fraction(shares[label]) for label in variants]
    if None in values:
        return year, None
    exact = tuple(Fraction(value) for value in values)
    if sum(exact) > 1:
        raise ValueError(f"Total fraction exceeds one in {year}")
    return year, exact


def _sorting_blocks(variants, roster, blocks):
    if blocks is None:
        return [range(len(variants))]
    if (not isinstance(blocks, Mapping) or blocks.keys() != roster
            or any(not isinstance(key, str) or not key.strip() for key in blocks.values())):
        raise ValueError("Expected a block mapping for every exact variant to a nonempty string")
    positions = {}
    for i, label in enumerate(variants):
        positions.setdefault(blocks[label], []).append(i)
    return list(positions.values())


def _half_l1(left, right):
    return sum((abs(a - b) for a, b in zip(left, right, strict=True)), Fraction(0)) / 2


def _decimal_text(value):
    numerator, denominator = value.as_integer_ratio()
    # Only factors two and five occur in the denominator. Their maximum
    # exponent is bounded by its bit length, which bounds the decimal scale.
    precision = numerator.bit_length() + denominator.bit_length() + 1
    context = Context(prec=precision, Emin=MIN_EMIN, Emax=MAX_EMAX, traps=[Inexact])
    return format(context.divide(Decimal(numerator), Decimal(denominator)), "f")


def sorting_loss(group, *, blocks=None, lag=1):
    """Compare named, within-block and fully sorted half-L1 at lag-separated endpoints.

    Pass a full group from ``analyze``. Each supplied block maps exact variant
    labels to a common key. With no mapping, all forms share one block.
    Quantities are exact decimal strings in the original corpus fraction units.
    A missing share at either endpoint makes that pair unknown. Missing shares
    at intervening years do not affect endpoint comparisons. The annual ledger
    must still contain every intervening year. Recorded zeros and ties remain
    valid. Return no pairs when the lag exceeds the available span.
    """
    if type(lag) is not int or lag < 1:
        raise ValueError("lag must be a positive integer")
    variants, roster, years = _sorting_panel(group)
    block_positions = _sorting_blocks(variants, roster, blocks)
    annual = [_sorting_snapshot(snapshot, variants, roster) for snapshot in years]
    result = []
    if any(after[0] != before[0] + 1 for before, after in pairwise(annual)):
        raise ValueError("Expected a consecutive annual calendar")
    for (before, left), (after, right) in zip(annual, annual[lag:]):
        row = dict(from_year=before, to_year=after, status="unknown", named=None, blocked=None,
                   ranked=None, loss=None, between=None)
        if left is not None and right is not None:
            named = _half_l1(left, right)
            ranked = _half_l1(sorted(left), sorted(right))
            blocked = sum(_half_l1(sorted(left[i] for i in positions),
                                   sorted(right[i] for i in positions))
                          for positions in block_positions)
            if not ranked <= blocked <= named:
                raise ValueError("Expected ranked <= blocked <= named sorting distances")
            row.update(status="observed", named=_decimal_text(named), blocked=_decimal_text(blocked),
                       ranked=_decimal_text(ranked), loss=_decimal_text(named - ranked),
                       between=_decimal_text(blocked - ranked))
        result.append(row)
    return result

def _pair_plan(pairs, groups):
    if isinstance(pairs, str):
        if pairs == "all":
            return None
        if pairs == "none":
            return {}
        raise ValueError("pairs must be 'all', 'none' or a sequence of triples")
    if not isinstance(pairs, (tuple, list)) or not pairs:
        raise ValueError("Expected a nonempty list of (group, first, second) triples")
    plan, seen = {}, set()
    for item in pairs:
        if not isinstance(item, (list, tuple)) or len(item) != 3 or not all(isinstance(x, str) for x in item):
            raise ValueError("Expected (group, first, second) triples")
        name, a, b = item
        key = name, frozenset((a, b))
        if name not in groups or a not in groups[name] or b not in groups[name] or a == b:
            raise ValueError(f"Unknown group, variant or self-pair: {item!r}")
        if key in seen:
            raise ValueError(f"Duplicate pair: {item!r}")
        seen.add(key)
        plan.setdefault(name, []).append((a, b))
    return plan


def analyze(records, *, endpoint, start_year=None, top_k=None, pairs="all",
            rank_evidence=False, relative_error=None, roster=None, normalization="NFC"):
    """Compare observed ranks on a calendar, with no fitted states or gap bridging.

    A declared roster fixes each group. Otherwise in-window variants define the panel. Omitted
    entries are unknown. Top-k sublists are visible only on fully observed,
    positive, uniquely ranked years. Pair directions use only the two forms
    involved. Decimal strings in the output preserve the comparison precision.
    """
    if top_k is not None and (type(top_k) is not int or top_k < 1):
        raise ValueError("top_k must be a positive integer")
    declared, relations = parse_roster(roster, normalization)
    years, groups = _panel(records, start_year, endpoint, declared, normalization)
    if type(rank_evidence) is not bool:
        raise ValueError("rank_evidence must be bool")
    delta = error_budget(relative_error)
    evidence = rank_evidence or delta is not None
    plan = _pair_plan(pairs, groups)
    lists, comparisons = [], []
    for group, series in groups.items():
        item = _group(group, series, years, top_k)
        if group in relations:
            item["relation"] = relations[group]
        lists.append(item)
        if evidence:
            item["rank_evidence"] = group_evidence(years, series, item["N0"], delta)
        choices = combinations(series, 2) if plan is None else plan.get(group, ())
        for first, second in choices:
            pair = _pair(group, first, second, years, series[first], series[second])
            if evidence:
                pair["rank_evidence"] = pair_evidence(pair, series[first], series[second], delta)
            comparisons.append(pair)
    result = dict(method="dynamics", source=SOURCE.copy(), start_year=years.start, endpoint=years.stop-1,
                  top_k=top_k, fraction_encoding="decimal_string", groups=lists, pairs=comparisons)
    if plan is not None:
        result["pair_scope"] = "selected" if plan else "none"
    if evidence:
        result["evidence_scope"] = dict(
            calendar="annual", gap_bridging=False, log_ratio="ln(first/second)",
            relative_error=str(delta) if delta is not None else None,
            perturbation="independent relative bounds, original unique-leader support, strict winners only"
                         if delta is not None else None)
    return result
