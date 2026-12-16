"""Controls for the analytical and exact finite rank model."""

from collections import Counter
import math
import unittest

from temporal_rank import analyze as analyze_measures
from temporal_rank.dynamics import analyze
from temporal_rank.model import finite_transition, fit_model, from_group, subsample


class ModelTests(unittest.TestCase):
    def test_open_planted(self):
        n0, n, tau, nu = 40, 100, .35, .12
        p = n0/n
        flux = 1-math.exp(-nu)*(p+(1-p)*math.exp(-tau))
        turnover = nu*(nu+tau)/(nu+p*tau)
        result = fit_model(n0,n,flux,turnover,None)
        self.assertEqual(result["status"],"fitted")
        self.assertAlmostEqual(result["tau"],tau,places=12)
        self.assertAlmostEqual(result["nu"],nu,places=12)
        self.assertAlmostEqual(sum(result["weights"].values()),1)
        self.assertAlmostEqual(result["rescaled"]["universal_curve_difference"],
                               result["rescaled"]["tau_r"]*result["rescaled"]["nu_r"]-1)
        self.assertEqual(result["regime"],"diffusion")
        sampled = subsample(result,3,intervals=6)
        self.assertAlmostEqual(sampled["tau"],1-(1-tau)**3)
        self.assertAlmostEqual(sampled["nu"],1-(1-nu)**3)
        self.assertAlmostEqual(sampled["turnover_rate"],(sampled["turnover"]-1)/6)
        self.assertGreater(sampled["mean_flux"],flux)

    def test_table_s2(self):
        # The PDF combined pp. 10 and 36 identify these two rows. Reported
        # empirical inputs are rounded to four decimal places.
        scientists = fit_model(1041,2614,.1578,.0343,.8083)
        self.assertAlmostEqual(scientists["tau"],.2767,delta=.001)
        self.assertAlmostEqual(scientists["nu"],.0147,delta=.0002)
        london = fit_model(636,636,0,0,.9207)
        self.assertAlmostEqual(london["tau"],.1728,delta=.0002)
        self.assertEqual(london["nu"],0)

    def test_inversion_resolves_small_nonzero_flux_and_turnover(self):
        for flux, turnover in [(1e-16, 1e-17), (1e-300, 1e-301), (.2, 1e-300)]:
            with self.subTest(flux=flux, turnover=turnover):
                result = fit_model(1, 2, flux, turnover, None)
                self.assertEqual(result["status"], "fitted")
                self.assertGreater(result["tau"], 0)
                self.assertGreater(result["nu"], 0)
                self.assertTrue(math.isclose(result["predicted"]["mean_flux"], flux, rel_tol=1e-12))
                self.assertTrue(math.isclose(result["predicted"]["turnover_rate"], turnover, rel_tol=1e-12))

    def test_inversion_domain_boundaries(self):
        p, tau, nu = .5, 1., .12
        flux = -math.expm1(-nu) - math.exp(-nu) * (1-p) * math.expm1(-tau)
        turnover = nu * (nu + tau) / (nu + p * tau)
        boundary = fit_model(1, 2, flux, turnover, None)
        self.assertEqual(boundary["status"], "fitted")
        self.assertTrue(math.isclose(boundary["tau"], 1., abs_tol=1e-13))
        self.assertEqual(fit_model(1, 2, flux + 1e-9, turnover, None)["status"], "indeterminate")
        self.assertEqual(fit_model(1, 2, 1e-300, 1e-299, None)["status"], "indeterminate")
        self.assertEqual(fit_model(1, 2, 1e-300, 1e-300, None)["status"], "indeterminate")
        self.assertEqual(fit_model(1, 2, .2, 1e-320, None)["status"], "indeterminate")
        self.assertEqual(fit_model(1, 10**325, .2, .1, None)["status"], "indeterminate")

    def test_closed_fit_accepts_rounded_probability_boundary(self):
        c = .85
        lower = c+(1-c)*math.exp(-1)
        self.assertEqual(fit_model(20, 20, 0, 0, lower, c=c)["tau"], 1.)
        self.assertEqual(fit_model(20, 20, 0, 0, 1., c=c)["tau"], 0.)
        self.assertEqual(fit_model(20, 20, 0, 0, lower-1e-10, c=c)["status"], "indeterminate")

    def test_s53_small_probabilities_and_turnover_growth(self):
        fit = dict(status="fitted", p=.5, c=.5, tau=4e-300, nu=1e-300)
        one = subsample(fit, 1)
        self.assertEqual(one["tau"], fit["tau"])
        self.assertEqual(one["nu"], fit["nu"])
        three = subsample(fit, 3, intervals=6)
        self.assertTrue(math.isclose(three["tau"], 12e-300, rel_tol=1e-14))
        self.assertTrue(math.isclose(three["nu"], 3e-300, rel_tol=1e-14))
        self.assertEqual(three["turnover"], 1.0)
        self.assertTrue(math.isclose(three["turnover_rate"], 9e-300, rel_tol=1e-14))
        saturated = subsample(dict(fit, tau=1., nu=0.), 4)
        self.assertEqual((saturated["tau"], saturated["nu"]), (1., 0.))

    def test_closed_odd_and_abstentions(self):
        closed = fit_model(3,3,0,0,.9)
        self.assertEqual(closed["c_effective"],1/3)
        self.assertAlmostEqual(closed["tau"],math.log(.5/.4))
        self.assertAlmostEqual(closed["threshold_sensitivity"]["tau"],math.log((2/3)/(.9-1/3)))
        for result in [fit_model(2,2,0,0,.6),fit_model(3,3,0,0,.4),
                       fit_model(2,9,.99,.10,None),fit_model(2,9,.1,.15,None),
                       fit_model(2,2,.1,.1,.85),fit_model(1,1,0,0,None)]:
            self.assertEqual(result["status"],"indeterminate")
            self.assertIsNone(result["tau"])
        self.assertGreater(fit_model(2,2,0,0,.6)["tau_unclipped"],1)
        with self.assertRaises(ValueError):
            fit_model(2,3,float("nan"),.01,.9)
        with self.assertRaises(ValueError):
            fit_model(3,2,0,0,.9)

    def test_finite_against_exhaustive_microsteps(self):
        # Independent enumeration of all (old position, new position) pairs.
        for n in (2,3):
            tau, nu = .6, .2
            actual = finite_transition(n,tau,nu)
            for r in range(n):
                probabilities = [float(j==r) for j in range(n)]
                for _ in range(n):
                    output = [0.0]*n
                    for k, weight in enumerate(probabilities):
                        counts = Counter()
                        for old in range(n):
                            for new in range(n):
                                deck = list(range(n))
                                deck.insert(new,deck.pop(old))
                                counts[deck.index(k)] += 1
                        for j in range(n):
                            output[j] += weight*(1-nu/n)*((1-tau)*(k==j)+tau*counts[j]/n**2)
                    probabilities = output
                for x,y in zip(actual[r],probabilities):
                    self.assertAlmostEqual(x,y)
                self.assertAlmostEqual(sum(actual[r]),(1-nu/n)**n)
        self.assertEqual(finite_transition(2,.7,.5,lag=0),[[1,0],[0,1]])
        self.assertEqual(finite_transition(2,0,0,lag=4),[[1,0],[0,1]])

    def test_finite_survival_does_not_lose_small_hazard(self):
        target = math.exp(-1)
        no_motion = finite_transition(2, 0., 1e-16, lag=10**16)
        self.assertEqual(no_motion, [[target, 0.], [0., target]])
        mixed = finite_transition(3, .4, 1e-16, lag=10**16)
        for row in mixed:
            self.assertTrue(math.isclose(math.fsum(row), target, rel_tol=1e-15))
            for entry in row:
                self.assertTrue(math.isclose(entry, target/3, rel_tol=1e-15))

    def test_group_inertia_and_gaps(self):
        records = []
        for y in range(2000,2010):
            for variant,freq in zip("abc",[.5,.3,.1] if y<2005 else [.3,.5,.1]):
                records.append(dict(group="example",variant=variant,year=y,frequency=str(freq)))
        group = analyze(records,endpoint=2009)["groups"][0]
        fit = from_group(group)
        self.assertEqual(fit["status"],"fitted")
        self.assertAlmostEqual(fit["observed"]["inertia"],8/9)
        self.assertEqual(fit["observed"]["mean_flux"],0)
        gapped = analyze([r for r in records if r["year"]!=2005],endpoint=2009)["groups"][0]
        self.assertEqual(from_group(gapped)["reason"],"requires_gap_free_regular_observations")

    def test_model_uses_the_same_decimal_top_boundary_as_measures(self):
        first = list(range(50,0,-1))
        second = first.copy()
        second[28], second[29] = second[29], second[28]
        records = [
            dict(group="example",variant=f"v{i}",year=year,frequency=value/50)
            for year, values in ((2021,first),(2022,second)) for i, value in enumerate(values)
        ]
        group, = analyze_measures(records,endpoint=2022,c=.58)["groups"]
        metric, = group["measures"]["inertia"]
        fit = from_group(group,c=.58)
        self.assertEqual(fit["top_size"],29)
        self.assertEqual(fit["observed"]["inertia"],metric["value"])
        self.assertEqual(metric["value"],28/29)


if __name__ == "__main__":
    unittest.main()
