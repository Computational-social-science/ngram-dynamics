"""Small exact oracles for observed annual and sampled ranking dynamics."""

from collections import Counter
from fractions import Fraction
from itertools import combinations, groupby, product
import unittest

from temporal_rank import analyze, diagnose
from temporal_rank.observed import compare_zeros


START = 2000
VARIANTS = ("A", "B", "C")
OMITTED = (None, None, None)
ABC = (3, 2, 1)
BCA = (1, 3, 2)
BASE = (None, 0, 1, 2, 3)
LAGS = (1, 2, 4)


def records(panel):
    # Omit completely unavailable years and interleave the remaining records in reverse.
    # The public interface must reconstruct the original calendar.
    return [
        dict(group="synthetic", year=START + i, variant=variant,
             frequency=None if value is None else value / 4)
        for i in reversed(range(len(panel))) if panel[i] != OMITTED
        for variant, value in reversed(list(zip(VARIANTS, panel[i], strict=True)))
    ]


def order(row, names=VARIANTS, *, include_zero=False):
    if None in row or (not include_zero and 0 in row) or len(set(row)) != len(row):
        return None
    # Determine each rank by counting strictly greater values.
    ranked = [None] * len(row)
    for name, value in zip(names, row, strict=True):
        ranked[sum(other > value for other in row)] = name
    return tuple(ranked)


def counts(orders):
    paired = [(a, b) for a, b in zip(orders, orders[1:]) if a and b]
    return dict(ordered_years=sum(map(bool, orders)), comparable_adjacent_transitions=len(paired),
                adjacent_changes=sum(a != b for a, b in paired))


def frac(numerator, denominator):
    return float(Fraction(numerator, denominator)) if denominator else None


def expected_leaders(orders):
    leaders = (visible[0] if visible else None for visible in orders)
    result = []
    for leader, years in groupby(enumerate(leaders, START), key=lambda row: row[1]):
        span = [year for year, _ in years]
        if leader is not None:
            result.append(dict(leader=leader, start_year=span[0], end_year=span[-1], years=len(span)))
    return result


def annual_status(row):
    if None in row:
        return "missing"
    if 0 in row:
        return "zero"
    return "ranked" if len(set(row)) == len(row) else "tie"


def pair_status(row):
    if None in row:
        return "missing"
    if row == (0, 0):
        return "double_zero"
    if 0 in row:
        return "one_zero"
    return "positive_tie" if row[0] == row[1] else "ordered"


class RankInvariantTests(unittest.TestCase):
    def assert_count_comparison(self, actual, default, with_zeros, *, possible_years, possible_transitions):
        self.assertEqual(actual["possible_years"], possible_years)
        self.assertEqual(actual["possible_adjacent_transitions"], possible_transitions)
        self.assertEqual(actual["positive_only"], default)
        self.assertEqual(actual["include_returned_zero"], with_zeros)
        for metric, increment in (
            ("ordered_years", "added_ordered_years"),
            ("comparable_adjacent_transitions", "added_comparable_adjacent_transitions"),
            ("adjacent_changes", "added_adjacent_changes"),
        ):
            self.assertEqual(actual[increment], with_zeros[metric] - default[metric])

    def check_annual(self, panel, report, k):
        group, = report["groups"]
        diagnostic, = diagnose(report)["groups"]
        inclusive, = compare_zeros(report)["groups"]
        statuses = [annual_status(row) for row in panel]
        default = [order(row) for row in panel]
        returned = [order(row, include_zero=True) for row in panel]
        shown = [row[:k] if row else None for row in default]
        shown_with_zeros = [row[:k] if row else None for row in returned]
        self.assertEqual([row["status"] for row in group["years"]], statuses)
        self.assertEqual([row["year"] for row in group["years"]], list(range(START, START + len(panel))))
        self.assertEqual(
            [tuple((r["variant"], r["rank"], r["R_N0"]) for r in row["ranks"]) if row["ranks"] else None
             for row in group["years"]],
            [tuple((v, rank, frac(rank, k)) for rank, v in enumerate(row, 1)) if row else None for row in shown],
        )
        self.assertEqual(diagnostic["leader_runs"], expected_leaders(shown))
        self.assertEqual(diagnostic["endpoint"]["abstained"], default[-1] is None)
        coverage = diagnostic["coverage"]
        cells = Counter(value for row in panel for value in row)
        self.assertEqual((coverage["expected_cells"], coverage["missing_cells"], coverage["zero_cells"]),
                         (len(panel) * len(VARIANTS), cells[None], cells[0]))
        self.assertEqual(coverage["year_status_counts"], {key: statuses.count(key) for key in
                                                         ("ranked", "missing", "zero", "tie")})
        for j, name in enumerate(VARIANTS):
            positives = [(row[j], START + i) for i, row in enumerate(panel) if row[j]]
            if positives:
                value, date = min(positives)
                observed_min = inclusive["coverage"]["by_variant"][name]
                self.assertEqual(Fraction(observed_min["min_positive"]), Fraction(value, 4))
                self.assertEqual(observed_min["min_positive_year"], date)
        for i in range(k):
            pairs = [(a[i], b[i]) for a, b in zip(shown, shown[1:]) if a and b]
            changes = sum(a != b for a, b in pairs)
            self.assertEqual(group["position_changes"][i], dict(rank=i + 1, changes=changes,
                                                                comparable_transitions=len(pairs),
                                                                C_R=frac(changes, len(pairs))))
        for i, (old, new) in enumerate(zip(shown, shown[1:])):
            step = group["transitions"][i]
            self.assertEqual((step["from_year"], step["to_year"]), (START + i, START + i + 1))
            if old is None or new is None:
                self.assertEqual(step["status"], "unknown")
                self.assertTrue(all(step[key] is None for key in ("F_t", "entrants", "exits", "displacement")))
                continue
            exits, entrants = set(old) - set(new), set(new) - set(old)
            self.assertEqual(step["status"], "observed")
            self.assertEqual((step["exits"], step["entrants"], step["F_t"]),
                             (sorted(exits), sorted(entrants), frac(len(exits), k)))
            retained = {v: new.index(v) - old.index(v) for v in set(old) & set(new)}
            self.assertEqual({row["variant"]: row["change"] for row in step["displacement"]}, retained)
            if k == len(VARIANTS):
                self.assertFalse(exits or entrants)
                self.assertEqual(sum(retained.values()), 0)

        self.assert_count_comparison(inclusive["full_menu"]["counts"], counts(shown), counts(shown_with_zeros),
                                     possible_years=len(panel), possible_transitions=len(panel) - 1)
        end = inclusive["full_menu"]["endpoint"]
        self.assertEqual(end["positive_only"]["status"], statuses[-1])
        self.assertEqual(end["include_returned_zero"]["status"],
                         "ranked" if returned[-1] else "missing" if None in panel[-1] else "tie")
        for policy, full, visible in (("positive_only", default, shown),
                                      ("include_returned_zero", returned, shown_with_zeros)):
            self.assertEqual(end[policy]["order"], list(full[-1]) if full[-1] else None)
            self.assertEqual(end[policy]["visible_order"], list(visible[-1]) if visible[-1] else None)

        pair_default_totals, pair_zero_totals = Counter(), Counter()
        for (a, b), pair, zero_pair in zip(combinations(range(3), 2), report["pairs"], inclusive["pairs"], strict=True):
            names = (VARIANTS[a], VARIANTS[b])
            values = [(row[a], row[b]) for row in panel]
            expected = [order(row, names) for row in values]
            zero_expected = [order(row, names, include_zero=True) for row in values]
            ordinary_counts, zero_counts = counts(expected), counts(zero_expected)
            self.assertEqual([row["status"] for row in pair["years"]], list(map(pair_status, values)))
            self.assertEqual(
                [(row["higher"], row["lower"]) if row["higher"] is not None else None for row in pair["years"]],
                expected,
            )
            self.assertEqual(pair["C1"], frac(ordinary_counts["adjacent_changes"],
                                              ordinary_counts["comparable_adjacent_transitions"]))
            self.assertEqual(pair["both_directions"], len(set(expected) - {None}) == 2)
            for policy, candidate in (("positive_only", expected), ("include_returned_zero", zero_expected)):
                self.assertEqual(zero_pair["endpoint"][policy]["order"],
                                 list(candidate[-1]) if candidate[-1] else None)
                self.assertEqual(zero_pair["endpoint"][policy]["status"],
                                 "ordered" if candidate[-1] else pair_status(values[-1]))
            self.assert_count_comparison(zero_pair["counts"], ordinary_counts, zero_counts,
                                         possible_years=len(panel), possible_transitions=len(panel) - 1)
            pair_default_totals.update(ordinary_counts)
            pair_zero_totals.update(zero_counts)
        self.assert_count_comparison(inclusive["pair_totals"], pair_default_totals, pair_zero_totals,
                                     possible_years=3 * len(panel), possible_transitions=3 * (len(panel) - 1))

    def check_sampled(self, panel, report, k, stride):
        group, = report["groups"]
        metric = group["measures"]
        diagnostic, = diagnose(report)["groups"]
        orders = {i: eligible[:k] for i, row in enumerate(panel) if (eligible := order(row)) is not None}
        slots = tuple(range(0, len(panel), stride))
        self.assertEqual(metric["sampling"]["sampled_years"], [START + i for i in slots])
        sampled_orders = [orders[i] for i in slots if i in orders]
        self.assertEqual(metric["sampling"]["ranked_years"], len(sampled_orders))

        # Enumerate all date pairs and inspect every original calendar year in each window.
        distinct = 0
        denominator = 0
        for supported, segment in groupby(range(len(panel)), key=orders.__contains__):
            across_segment = [orders[i] for i in segment if supported and i in slots]
            if across_segment:
                distinct += len(set().union(*across_segment)) - k
                denominator += k * (len(across_segment) - 1)
        turnover = metric["turnover"]
        self.assertEqual(turnover["distinct"], len(set().union(*sampled_orders)))
        self.assertEqual(turnover["new_members_within_stretches"], distinct)
        self.assertEqual(turnover["denominator"], denominator)
        self.assertEqual(turnover["mean_rate"], frac(distinct, denominator))

        for lag, matrix, inertia, reported in zip(LAGS, metric["success_surprise"], metric["inertia"],
                                                  diagnostic["denominators"]["success_by_lag"], strict=True):
            candidates = [(i, j) for i, j in combinations(slots, 2) if j - i == lag * stride]
            endpoints = [(i, j) for i, j in candidates if i in orders and j in orders]
            windows = [(orders[i], orders[j]) for i, j in endpoints
                       if set(range(i, j + 1)) <= orders.keys()]
            support = dict(possible_windows=len(candidates), endpoint_supported_windows=len(endpoints),
                           gap_free_windows=len(windows), excluded_gap_windows=len(endpoints) - len(windows))
            for observed in (matrix, inertia, reported):
                self.assertEqual((observed["lag"], observed["lag_years"]), (lag, lag * stride))
                self.assertEqual(observed["support"], support)
            top = k // 2
            self.assertEqual(matrix["top_size"], top)
            if not top:
                self.assertIsNone(matrix["rows"])
                self.assertIsNone(inertia["denominator"])
                self.assertIsNone(reported["top"])
                self.assertIsNone(reported["bottom"])
            else:
                top_hits = sum(len(set(a[:top]) & set(b[:top])) for a, b in windows)
                for start, positions in (("top", slice(None, top)), ("bottom", slice(top, None))):
                    capacity = top if start == "top" else k - top
                    region = matrix["rows"][start]
                    self.assertEqual(region["denominator"], capacity * len(windows))
                    self.assertEqual(reported[start], region["denominator"])
                    destinations = {
                        "top": sum(len(set(a[positions]) & set(b[:top])) for a, b in windows),
                        "bottom": sum(len(set(a[positions]) & set(b[top:])) for a, b in windows),
                        "outside": sum(len(set(a[positions]) - set(b)) for a, b in windows),
                    }
                    self.assertEqual(region["counts"], destinations)
                    self.assertEqual(region["probabilities"],
                                     {key: frac(value, region["denominator"]) for key, value in destinations.items()})
                self.assertEqual((inertia["counts"], inertia["value"]), (top_hits, frac(top_hits, top * len(windows))))
            if lag != 1:
                continue
            self.assertEqual(metric["sampling"]["adjacent_support"], support)
            flux = metric["flux"]
            exits = sum(len(set(a) - set(b)) for a, b in windows)
            self.assertEqual((flux["transitions"], flux["exits"], flux["denominator"], flux["mean"]),
                             (len(windows), exits, k * len(windows), frac(exits, k * len(windows))))
            self.assertEqual(denominator, flux["denominator"])
            for i, (change, displacement) in enumerate(zip(metric["change"], metric["displacement"]["by_rank"],
                                                           strict=True)):
                num = sum(a[i] != b[i] for a, b in windows)
                self.assertEqual((change["changes"], change["denominator"], change["C_R"]),
                                 (num, len(windows), frac(num, len(windows))))
                destinations = Counter(b.index(a[i]) + 1 if a[i] in b else "outside" for a, b in windows)
                self.assertEqual(displacement["denominator"], len(windows))
                self.assertEqual({row["rank"]: row["count"] for row in displacement["destinations"]}, destinations)

    def test_exhaustive_annual_rows_with_available_or_omitted_neighbors(self):
        # Every distinct three-cell state over missing, zero and three positive values.
        for row, k in product(product(BASE, repeat=3), (1, 2, 3)):
            with self.subTest(row=row, top_k=k):
                panel = (ABC, BCA, row)
                report = analyze(records(panel), start_year=START, endpoint=START + 2, top_k=None if k == 3 else k)
                self.check_annual(panel, report, k)

    def test_lags_and_fixed_or_truncated_membership_against_calendar_oracle(self):
        # Enumerate reversals, wholly omitted years, and each reason a row cannot be ranked.
        choices = (ABC, BCA, OMITTED, (3, 2, None), (3, 2, 0), (3, 2, 2))
        for middle, k, stride in product(product(choices, repeat=3), (1, 2, 3), (1, 2)):
            with self.subTest(middle=middle, top_k=k, stride=stride):
                panel = (OMITTED, ABC, *middle, BCA, ABC)
                report = analyze(records(panel), start_year=START, endpoint=START + len(panel) - 1,
                                 top_k=None if k == 3 else k, lags=LAGS, stride=stride)
                self.check_sampled(panel, report, k, stride)
