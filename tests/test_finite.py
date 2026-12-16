"""Check finite endpoint observables by enumerating microscopic deck updates."""

from collections import defaultdict
from fractions import Fraction
from itertools import product
import math
import unittest

from temporal_rank.finite import finite_observables


def trajectories(n, tau, nu, lag):
    # A zero is an untracked slot. Erasing one leaves all tagged original
    # identities available for exact counting without tracking newborn names.
    paths = {tuple(range(1, n+1)): Fraction(1)}
    moves = [(None, 1-tau), *((move, tau/n**2) for move in product(range(n), repeat=2))]
    replacements = [(None, 1-nu), *((i, nu/n) for i in range(n))]
    for _ in range(n*lag):
        updated = defaultdict(Fraction)
        for deck, mass in paths.items():
            for (move, displacement), (replace, replacement) in product(moves, replacements):
                if displacement == 0 or replacement == 0:
                    continue
                new = list(deck)
                if move is not None:
                    old, target = move
                    new.insert(target, new.pop(old))
                if replace is not None:
                    new[replace] = 0
                updated[tuple(new)] += mass*displacement*replacement
        paths = updated
    return paths


class FiniteObservableTests(unittest.TestCase):
    def test_open_and_full_lists_against_rational_oracle(self):
        n = 3
        cases = ((Fraction(1, 2), Fraction(1, 3)), (Fraction(1, 2), Fraction(0)),
                 (Fraction(0), Fraction(1, 3)), (Fraction(0), Fraction(0)))
        for (tau, nu), lag in product(cases, (0, 1, 2)):
            paths = trajectories(n, tau, nu, lag)
            self.assertEqual(sum(paths.values()), 1)
            for n0 in range(1, n+1):
                with self.subTest(n0=n0, tau=tau, nu=nu, lag=lag):
                    observed = finite_observables(n0, n, float(tau), float(nu), lag=lag)
                    top = n0 // 2
                    self.assertEqual((observed["N0"], observed["N"], observed["lag"], observed["top_size"],
                                      observed["c_effective"]), (n0, n, lag, top, top/n0))
                    self.assertEqual(observed["p"], n0/n)
                    self.assertEqual(observed["status"], "finite_model")
                    expected_exits = []
                    for rank, row in enumerate(observed["by_rank"], 1):
                        self.assertEqual(row["origin_rank"], rank)
                        visible = [sum(mass for deck, mass in paths.items() if deck[i] == rank) for i in range(n0)]
                        outside = sum(mass for deck, mass in paths.items() if rank in deck[n0:])
                        replaced = sum(mass for deck, mass in paths.items() if rank not in deck)
                        change = sum(mass for deck, mass in paths.items() if deck[rank-1] != rank)
                        exit_probability = sum(mass for deck, mass in paths.items() if rank not in deck[:n0])
                        self.assertEqual(exit_probability, outside+replaced)
                        expected_exits.append(exit_probability)
                        for actual, expected in (
                            (*zip(row["visible_displacement"], visible, strict=True),
                             (row["alive_outside"], outside), (row["replacement"], replaced),
                             (row["position_change"], change), (row["endpoint_exit"], exit_probability))
                        ):
                            self.assertAlmostEqual(actual, float(expected), places=14)
                        self.assertAlmostEqual(sum(row["visible_displacement"]) + row["alive_outside"]
                                               + row["replacement"], 1, places=14)
                    self.assertAlmostEqual(observed["endpoint_exit_mean"], float(sum(expected_exits)/n0))
                    if lag == 1:
                        self.assertEqual(observed["mean_flux"], observed["endpoint_exit_mean"])
                    else:
                        self.assertNotIn("mean_flux", observed)
                    if top:
                        inertia = sum(m*len(set(d[:top]) & set(range(1,top+1))) for d, m in paths.items())/top
                        self.assertAlmostEqual(observed["top_inertia"], float(inertia), places=14)
                    else:
                        self.assertIsNone(observed["top_inertia"])

    def test_singleton_lag_zero_and_certain_replacement(self):
        identity = finite_observables(1, 1, 1, 1, lag=0)
        replaced = finite_observables(1, 1, 1, 1)
        self.assertEqual(identity["by_rank"][0]["visible_displacement"], [1.])
        self.assertEqual(identity["endpoint_exit_mean"], 0)
        self.assertEqual(replaced["mean_flux"], 1)
        self.assertEqual(replaced["by_rank"][0], dict(origin_rank=1, visible_displacement=[0.],
                                                      alive_outside=0., replacement=1., position_change=1.,
                                                      endpoint_exit=1.))
        self.assertIsNone(replaced["top_inertia"])

    def test_tiny_nonzero_replacement_and_exact_decimal_threshold(self):
        for nu in (1e-20, math.nextafter(0., 1.)):
            with self.subTest(nu=nu):
                result = finite_observables(2, 3, 0, nu, lag=2)
                self.assertEqual(result["endpoint_exit_mean"], 2*nu)
                self.assertEqual(result["by_rank"][0]["replacement"], 2*nu)
                self.assertEqual(result["by_rank"][0]["position_change"], 2*nu)
        self.assertEqual(finite_observables(50, 50, 0, 0, c=.58, lag=0)["top_size"], 29)

    def test_long_lag_accumulates_tiny_hazard(self):
        result = finite_observables(2, 2, 0, 1e-16, lag=10**16)
        for row in result["by_rank"]:
            self.assertAlmostEqual(sum(row["visible_displacement"]), math.exp(-1), places=15)
            self.assertAlmostEqual(row["replacement"], -math.expm1(-1), places=15)
            self.assertAlmostEqual(sum(row["visible_displacement"]) + row["replacement"], 1, places=15)
        self.assertAlmostEqual(result["endpoint_exit_mean"], -math.expm1(-1), places=15)
        self.assertAlmostEqual(result["top_inertia"], math.exp(-1), places=15)

    def test_bad_parameters(self):
        for args, keywords in (
            ((2, 1, .2, .2), {}), ((True, 2, .2, .2), {}), ((1, 2, -1, .2), {}),
            ((1, 2, .2, None), {}), ((1, 2, .2, .2), {"c": 1}),
            ((1, 2, .2, .2), {"lag": -1}),
        ):
            with self.assertRaises(ValueError):
                finite_observables(*args, **keywords)
