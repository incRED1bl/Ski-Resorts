import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.diagnostic import het_breuschpagan

from scripts.diagnose_ols import (
    compare_standard_errors,
    plot_residuals_vs_fitted,
    run_heteroskedasticity_tests,
)


class DiagnoseOlsTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        n = 40
        log_slopes = np.linspace(1.0, 5.0, n)
        vertical = np.tile([1.0, 2.0, 3.0, 4.0], n // 4)
        countries = np.repeat(["Austria", "France"], n // 2)
        country_effect = np.where(countries == "France", 0.5, 0.0)
        # Deliberately heteroskedastic noise growing with log_slopes.
        noise = rng.normal(0.0, 0.05 * log_slopes**2)
        self.sample = pd.DataFrame(
            {
                "ID": [str(i) for i in range(n)],
                "Country": countries,
                "Total slopes": np.exp(log_slopes),
                "Price": np.exp(
                    2.5 + 0.3 * log_slopes + 0.08 * vertical + country_effect + noise
                ),
                "Highest point": 1500.0 + 100.0 * vertical,
                "Lowest point": 1500.0,
            }
        )
        self.reference = pd.DataFrame(
            {
                "log_price": np.log(self.sample["Price"]),
                "log_slopes": log_slopes,
                "vertical_100m": vertical,
                "Country": countries,
            }
        )

    def test_compare_standard_errors_matches_statsmodels(self):
        table = compare_standard_errors(self.sample).set_index("se_type")
        self.assertEqual(list(table.index), ["classical", "HC3"])

        ols = smf.ols(
            "log_price ~ log_slopes + vertical_100m + C(Country)", data=self.reference
        ).fit()
        hc3 = ols.get_robustcov_results(cov_type="HC3", use_t=False)
        idx = ols.model.exog_names.index("log_slopes")

        for label, fit in [("classical", ols), ("HC3", hc3)]:
            with self.subTest(se_type=label):
                row = table.loc[label]
                params = np.asarray(fit.params, dtype=float)
                bse = np.asarray(fit.bse, dtype=float)
                ci = np.asarray(fit.conf_int(), dtype=float)
                pvals = np.asarray(fit.pvalues, dtype=float)

                self.assertEqual(row["n"], len(self.sample))
                self.assertEqual(row["countries"], 2)
                self.assertAlmostEqual(row["beta_log_slopes"], params[idx])
                self.assertAlmostEqual(row["se"], bse[idx])
                self.assertAlmostEqual(row["ci_95_low"], ci[idx, 0])
                self.assertAlmostEqual(row["ci_95_high"], ci[idx, 1])
                self.assertAlmostEqual(row["p_value"], pvals[idx])

    def test_heteroskedasticity_tests_match_statsmodels_and_detect_het(self):
        tests = run_heteroskedasticity_tests(self.sample).set_index("test")
        self.assertEqual(list(tests.index), ["breusch_pagan", "white_special_fitted"])

        ols = smf.ols(
            "log_price ~ log_slopes + vertical_100m + C(Country)", data=self.reference
        ).fit()
        bp_lm, bp_p, bp_f, bp_fp = het_breuschpagan(ols.resid, ols.model.exog)
        self.assertAlmostEqual(tests.loc["breusch_pagan", "lm_stat"], bp_lm)
        self.assertAlmostEqual(tests.loc["breusch_pagan", "lm_pvalue"], bp_p)
        self.assertAlmostEqual(tests.loc["breusch_pagan", "f_stat"], bp_f)
        self.assertAlmostEqual(tests.loc["breusch_pagan", "f_pvalue"], bp_fp)
        self.assertLess(tests.loc["breusch_pagan", "lm_pvalue"], 0.05)

        fitted_exog = sm.add_constant(
            np.column_stack([ols.fittedvalues, ols.fittedvalues**2])
        )
        sw_lm, sw_p, _, _ = het_breuschpagan(ols.resid, fitted_exog)
        self.assertAlmostEqual(tests.loc["white_special_fitted", "lm_stat"], sw_lm)
        self.assertAlmostEqual(tests.loc["white_special_fitted", "lm_pvalue"], sw_p)

    def test_singleton_country_rejected_for_hc3(self):
        invalid = self.sample.copy()
        invalid.loc[0, "Country"] = "Singleton"
        with self.assertRaisesRegex(ValueError, "leverage below one"):
            compare_standard_errors(invalid)

    def test_plot_residuals_vs_fitted_writes_png(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "residuals.png"
            fig = plot_residuals_vs_fitted(self.sample, out)
            ax = fig.axes[0]
            self.assertIn("ln(Price)", ax.get_xlabel())
            self.assertIn("OLS residuals", ax.get_ylabel())
            self.assertTrue(out.exists())
            self.assertGreater(out.stat().st_size, 0)
