import unittest

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from scripts.estimate_ols import estimate


class EstimateOlsTest(unittest.TestCase):
    def setUp(self):
        log_slopes = np.array([1, 2, 3, 4, 2, 3, 5, 6], dtype=float)
        vertical = np.array([1, 1, 3, 2, 2, 1, 2, 3], dtype=float)
        country_effect = np.repeat([0, 0.7], 4)
        noise = np.array([0.02, -0.03, 0.05, -0.03, -0.03, 0.04, 0.01, -0.02])
        self.sample = pd.DataFrame(
            {
                "ID": range(8),
                "Country": np.repeat(["A", "B"], 4),
                "Total slopes": np.exp(log_slopes),
                "Price": np.exp(
                    2 + 0.6 * log_slopes + 0.1 * vertical + country_effect + noise
                ),
                "Highest point": 1400 + 100 * vertical,
                "Lowest point": 1400,
            }
        )
        self.reference = pd.DataFrame(
            {
                "y": np.log(self.sample["Price"]),
                "x": log_slopes,
                "v": vertical,
                "c": country_effect,
            }
        )

    def test_both_models_use_same_sample_and_report_hc3(self):
        table = estimate(self.sample).set_index("model")
        self.assertEqual(list(table.index), ["simple", "main"])
        for name, formula in [("simple", "y ~ x"), ("main", "y ~ x + v + c")]:
            with self.subTest(model=name):
                expected = smf.ols(formula, self.reference).fit(
                    cov_type="HC3", use_t=False
                )
                result = table.loc[name]
                self.assertEqual(result["n"], 8)
                self.assertEqual(result["countries"], 2)
                self.assertEqual(result["se_type"], "HC3")
                self.assertAlmostEqual(result["r_squared"], expected.rsquared)
                self.assertAlmostEqual(result["beta_log_slopes"], expected.params["x"])
                np.testing.assert_allclose(
                    result[["ci_95_low", "ci_95_high"]].to_numpy(dtype=float),
                    expected.conf_int().loc["x"],
                )
                self.assertAlmostEqual(result["p_value"], expected.pvalues["x"])
                self.assertAlmostEqual(
                    result["p_value_beta_gt_zero"], expected.pvalues["x"] / 2
                )
                self.assertAlmostEqual(
                    result["effect_10pct"], 100 * (1.1 ** expected.params["x"] - 1)
                )

    def test_invalid_row_is_reported_instead_of_dropped(self):
        for column, value in [
            ("Price", 0),
            ("Total slopes", np.nan),
            ("Highest point", 1300),
        ]:
            with self.subTest(column=column):
                invalid = self.sample.copy()
                invalid.loc[0, column] = value
                with self.assertRaises(ValueError):
                    estimate(invalid)

    def test_zero_vertical_drop_is_allowed(self):
        self.sample.loc[0, "Highest point"] = self.sample.loc[0, "Lowest point"]
        self.assertEqual(estimate(self.sample)["n"].tolist(), [8, 8])

    def test_duplicate_id_is_rejected(self):
        self.sample.loc[0, "ID"] = self.sample.loc[1, "ID"]
        with self.assertRaisesRegex(ValueError, "ID"):
            estimate(self.sample)

    def test_singleton_country_prevents_hc3(self):
        self.sample.loc[0, "Country"] = "C"
        with self.assertRaisesRegex(ValueError, "HC3 requires leverage below one"):
            estimate(self.sample)
