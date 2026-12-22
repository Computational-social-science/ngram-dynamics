"""Optional numeric ordering of returned observations, including zero."""

from collections import defaultdict
from decimal import Decimal


def _counts(orders):
    comparable = changes = 0
    for prior, current in zip(orders, orders[1:]):
        if prior is not None and current is not None:
            comparable += 1
            changes += prior != current
    return dict(ordered_years=sum(order is not None for order in orders),
                comparable_adjacent_transitions=comparable, adjacent_changes=changes)


def _comparison(positive, returned, possible_years, possible_transitions):
    return dict(
        possible_years=possible_years,
        possible_adjacent_transitions=possible_transitions,
        positive_only=positive,
        include_returned_zero=returned,
        added_ordered_years=returned["ordered_years"] - positive["ordered_years"],
        added_comparable_adjacent_transitions=(returned["comparable_adjacent_transitions"]
                                               - positive["comparable_adjacent_transitions"]),
        added_adjacent_changes=returned["adjacent_changes"] - positive["adjacent_changes"],
    )


def _compare_orders(baseline, inclusive):
    return _comparison(_counts(baseline), _counts(inclusive), len(inclusive), len(inclusive) - 1)


def _pair_totals(pairs, calendar_years):
    totals = {}
    for policy in ("positive_only", "include_returned_zero"):
        totals[policy] = {
            key: sum(pair["counts"][policy][key] for pair in pairs)
            for key in ("ordered_years", "comparable_adjacent_transitions", "adjacent_changes")
        }
    return _comparison(totals["positive_only"], totals["include_returned_zero"],
                       len(pairs) * calendar_years, len(pairs) * (calendar_years - 1))


def _pair(pair):
    first, second = pair["first"], pair["second"]
    baseline, inclusive = [], []
    for row in pair["years"]:
        status = row["status"]
        order = [row["higher"], row["lower"]] if status == "ordered" else None
        baseline.append(order)
        if status == "one_zero":
            order = [second, first] if Decimal(row["first_fraction"]) == 0 else [first, second]
        inclusive.append(order)
    return dict(
        first=first, second=second,
        endpoint=dict(
            year=row["year"], first_fraction=row["first_fraction"], second_fraction=row["second_fraction"],
            positive_only=dict(status=status, order=baseline[-1]),
            include_returned_zero=dict(status="ordered" if inclusive[-1] is not None else status,
                                       order=inclusive[-1]),
        ),
        counts=_compare_orders(baseline, inclusive),
    )


def _group(group, pairs):
    coverage = {
        variant: dict(missing=0, zero=0, positive=0, min_positive=None, min_positive_year=None)
        for variant in group["variants"]
    }
    baseline, inclusive = [], []
    k = group["N0"]
    for row in group["years"]:
        values = {}
        for variant, fraction in row["fractions"].items():
            summary = coverage[variant]
            if fraction is None:
                summary["missing"] += 1
                continue
            value = values[variant] = Decimal(fraction)
            if value == 0:
                summary["zero"] += 1
            else:
                summary["positive"] += 1
                minimum = summary["min_positive"]
                if minimum is None or value < Decimal(minimum):
                    summary.update(min_positive=fraction, min_positive_year=row["year"])

        if len(values) != len(coverage):
            status, order = "missing", None
        elif len(set(values.values())) != len(values):
            status, order = "tie", None
        else:
            status, order = "ranked", sorted(values, key=values.__getitem__, reverse=True)
        baseline.append(order[:k] if row["status"] == "ranked" else None)
        inclusive.append(order[:k] if order is not None else None)

    pairs = [_pair(pair) for pair in pairs]
    return dict(
        group=group["group"],
        coverage=dict(
            **{key: sum(item[key] for item in coverage.values()) for key in ("missing", "zero", "positive")},
            by_variant=coverage,
        ),
        pairs=pairs,
        pair_totals=_pair_totals(pairs, len(group["years"])),
        full_menu=dict(
            endpoint=dict(
                year=row["year"], fractions=dict(row["fractions"]),
                positive_only=dict(status=row["status"], order=order if baseline[-1] is not None else None,
                                   visible_order=baseline[-1]),
                include_returned_zero=dict(status=status, order=order, visible_order=inclusive[-1]),
            ),
            counts=_compare_orders(baseline, inclusive),
        ),
    )


def compare_zeros(report):
    """Summarize giving returned zeros their numeric order in a dynamics report.

    Pairs use only their own observations. A full-menu order requires all
    variants to be present and distinct before any top-k truncation. Full-menu
    change counts compare the visible orders. Counts use consecutive calendar
    years and never bridge unresolved rows, regardless of the primary stride.
    Pair totals sum across requested pairs in a group, in pair-years and pair-transitions.
    The earliest year attaining a minimum positive fraction is reported.
    """
    if report.get("method") != "dynamics":
        raise ValueError("Zero comparison requires a Temporal Rank Dynamics analysis report")
    pairs_by_group = defaultdict(list)
    for pair in report["pairs"]:
        pairs_by_group[pair["group"]].append(pair)
    return dict(
        **({"pair_scope": report["pair_scope"]} if "pair_scope" in report else {}),
        start_year=report["start_year"], endpoint=report["endpoint"], top_k=report["top_k"],
        groups=[_group(group, pairs_by_group[group["group"]]) for group in report["groups"]],
    )
