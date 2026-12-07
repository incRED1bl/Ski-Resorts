import unittest
from math import sqrt

import pandas as pd
import statsmodels.formula.api as smf


class InferenceTest(unittest.TestCase):
    def test_hc3_for_difference_in_group_means(self):
        data = pd.DataFrame({"group": [0, 0, 1, 1], "y": [1, 3, 4, 8]})
        fit = smf.ols("y ~ group", data=data).fit(cov_type="HC3")

        self.assertAlmostEqual(fit.params["group"], 4)
        self.assertAlmostEqual(fit.bse["group"], sqrt(10))
