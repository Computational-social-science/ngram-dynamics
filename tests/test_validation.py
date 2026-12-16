"""Synthetic controls for finite-system simulation and numerical comparison."""

import importlib.util
import unittest

from temporal_rank.model import fit_model
from temporal_rank.validation import author_solver, bootstrap, calibrate, simulate


class ValidationTests(unittest.TestCase):
    def test_simulation_mechanics(self):
        quiet = simulate(2,2,0,0,6)
        self.assertEqual((quiet["mean_flux"],quiet["turnover_rate"],quiet["inertia"]),(0,0,1))
        self.assertEqual(quiet["microsteps"],10)
        replacement = simulate(1,1,0,1,6)
        self.assertEqual((replacement["distinct"],replacement["mean_flux"],replacement["turnover_rate"]),(6,1,1))
        finite = simulate(3,5,.7,.4,15,seed=47)
        self.assertEqual(finite,simulate(3,5,.7,.4,15,seed=47))
        self.assertGreater(finite["mean_flux"],0)
        self.assertGreaterEqual(finite["mean_flux"],finite["turnover_rate"])

    def test_simulation_uses_the_decimal_top_boundary(self):
        # With seed 0, 21 of the original top 29 remain after 50 microsteps.
        result = simulate(50,50,1,0,2,c=.58,seed=0)
        self.assertEqual(result["inertia"],21/29)

    def test_bootstrap_includes_unfittable_simulations(self):
        fit = fit_model(2,2,0,0,.7)
        self.assertEqual(fit["status"],"fitted")
        result = bootstrap(fit,5,replicates=30,seed=108)
        self.assertEqual(result,bootstrap(fit,5,replicates=30,seed=108))
        self.assertGreater(result["invalid_refits"],0)
        self.assertGreater(result["valid_refits"],0)
        self.assertEqual(sum(result["invalid_reasons"].values()),result["invalid_refits"])
        self.assertEqual(result["estimates"]["mean_flux"]["n"],30)
        self.assertEqual(result["estimates"]["tau"]["n"],result["valid_refits"])
        self.assertEqual(result["estimates"]["mean_flux"]["percentile_95"],[0,0])

    def test_calibration_and_invalid_input(self):
        fit = fit_model(4,10,.2,.1,.9)
        self.assertEqual(fit["status"],"fitted")
        trial = calibrate(fit,10,[4,7,10],replicates=12,seed=71)
        self.assertEqual(trial,calibrate(fit,10,[10,4,7],replicates=12,seed=71))
        self.assertEqual(trial["N_sim"],min(trial["candidates"],key=lambda r:(r["distance"],r["N"]))["N"])
        with self.assertRaises(ValueError):
            simulate(2,3,1.1,0,5)
        with self.assertRaises(ValueError):
            simulate(4,3,0,0,5)
        with self.assertRaises(ValueError):
            bootstrap(fit,1000,replicates=100,n_sim=7,max_microsteps=10)
        with self.assertRaises(ValueError):
            calibrate(fit,5,[3],replicates=2)
        with self.assertRaises(ValueError):
            bootstrap(fit_model(2,2,0,0,.6),10)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional SciPy is unavailable")
    def test_pinned_english_author_convention(self):
        result = author_solver(17750,124464,.12719367254578515,.01805422323732183)
        self.assertTrue(result["converged"])
        self.assertAlmostEqual(result["tau"],.15655876802012186,places=12)
        self.assertAlmostEqual(result["nu"],.0028516483258851583,places=12)
        self.assertGreater(result["absolute_residual"],1e-8)
        exact = fit_model(17750,124464,.12719367254578515,.01805422323732183,.8928361664954725)
        self.assertLess(abs(exact["residuals"]["mean_flux"]),1e-12)
        self.assertNotAlmostEqual(exact["tau"],result["tau"],places=6)


if __name__ == "__main__":
    unittest.main()
