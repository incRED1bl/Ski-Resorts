import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.diagnostic import het_breuschpagan

from scripts.diagnose_ols import (
    compare_se,
    fit_main,
    heteroskedasticity_tests,
    plot_residuals,
)


class DiagnoseOlsTest(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        n = 40
        log_slopes = np.linspace(1.0, 5.0, n)
        vertical = np.tile([1.0, 2.0, 3.0, 4.0], n // 4)
        countries = np.repeat(["Austria", "France"], n // 2)
        noise = rng.normal(0.0, 0.05 * log_slopes**2)
        self.sample = pd.DataFrame(
            {
                "ID": range(n),
                "Country": countries,
                "Total slopes": np.exp(log_slopes),
                "Price": np.exp(
                    2.5
                    + 0.3 * log_slopes
                    + 0.08 * vertical
                    + np.where(countries == "France", 0.5, 0.0)
                    + noise
                ),
                "Highest point": 1500.0 + 100.0 * vertical,
                "Lowest point": 1500.0,
            }
        )
        self.ols = fit_main(self.sample)

    def test_compare_se_matches_statsmodels(self):
        table = compare_se(self.ols, n_countries=2).set_index("se_type")
        hc3 = self.ols.get_robustcov_results(cov_type="HC3", use_t=False)
        idx = self.ols.model.exog_names.index("log_slopes")

        for label, fit in [("classical", self.ols), ("HC3", hc3)]:
            row = table.loc[label]
            self.assertAlmostEqual(row["beta_log_slopes"], np.asarray(fit.params)[idx])
            self.assertAlmostEqual(row["se"], np.asarray(fit.bse)[idx])
            self.assertAlmostEqual(row["p_value"], np.asarray(fit.pvalues)[idx])

    def test_heteroskedasticity_tests_match_statsmodels(self):
        tests = heteroskedasticity_tests(self.ols).set_index("test")
        bp_lm, bp_p, _, _ = het_breuschpagan(self.ols.resid, self.ols.model.exog)
        self.assertAlmostEqual(tests.loc["breusch_pagan", "lm_stat"], bp_lm)
        self.assertLess(tests.loc["breusch_pagan", "lm_pvalue"], 0.05)

        fitted = np.asarray(self.ols.fittedvalues)
        sw_lm, _, _, _ = het_breuschpagan(
            self.ols.resid, sm.add_constant(np.column_stack([fitted, fitted**2]))
        )
        self.assertAlmostEqual(tests.loc["white_special_fitted", "lm_stat"], sw_lm)

    def test_plot_residuals_writes_png(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            out = Path(tmpdir) / "residuals.png"
            fig = plot_residuals(self.ols, n_countries=2, output_path=out)
            ax = fig.axes[0]
            self.assertIn("ln(Price)", ax.get_xlabel())
            self.assertIn("OLS residuals", ax.get_ylabel())
            self.assertGreater(out.stat().st_size, 0)
