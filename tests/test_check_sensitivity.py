import unittest

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from scripts.check_sensitivity import FORMULA, TERM, sensitivity


class SensitivityTest(unittest.TestCase):
    def test_influence_matches_direct_case_deletion_and_joint_refits(self):
        rng = np.random.default_rng(42)
        n = 60
        data = pd.DataFrame(
            {
                "ID": [f"{index:02d}" for index in range(n)],
                "Resort": [f"Resort {index}" for index in range(n)],
                "Country": np.repeat(["A", "B", "C"], [24, 20, 16]),
                "Total slopes": rng.uniform(5, 200, n),
                "Highest point": rng.uniform(1000, 3000, n),
                "Lowest point": rng.uniform(100, 800, n),
            }
        )
        data["Price"] = 25 * np.sqrt(data["Total slopes"]) + rng.normal(0, 10, n)
        results, influential = sensitivity(data)

        data = data.assign(
            log_price=np.log(data["Price"]),
            log_slopes=np.log(data["Total slopes"]),
            vertical_100m=(data["Highest point"] - data["Lowest point"]) / 100,
        )
        baseline = smf.ols(FORMULA, data=data).fit()
        deltas = {}
        for index, resort_id in data["ID"].items():
            fit = smf.ols(FORMULA, data=data.drop(index=index)).fit()
            deltas[resort_id] = fit.params[TERM] - baseline.params[TERM]
        ranked = sorted(deltas, key=lambda resort_id: -abs(deltas[resort_id]))[:5]
        self.assertEqual(influential["ID"].tolist(), ranked)
        np.testing.assert_allclose(
            influential["delta_beta"], [deltas[i] for i in ranked]
        )

        self.assertEqual(results["n"].tolist(), [n, 36, n - 5])
        self.assertEqual(results.loc[1, "excluded"], "A")
        for row, subset in zip(
            results.itertuples(),
            (data, data[data["Country"] != "A"], data[~data["ID"].isin(ranked)]),
            strict=True,
        ):
            fit = smf.ols(FORMULA, data=subset).fit(cov_type="HC3", use_t=False)
            self.assertAlmostEqual(row.beta_log_slopes, fit.params[TERM])
            np.testing.assert_allclose(
                [row.ci_95_low, row.ci_95_high], fit.conf_int().loc[TERM]
            )
