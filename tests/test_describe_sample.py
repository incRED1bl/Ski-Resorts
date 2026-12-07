import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.describe_sample import (
    plot_price_vs_slopes,
    summarize,
    summarize_countries,
)


class DescribeSampleTest(unittest.TestCase):
    def setUp(self):
        self.sample = pd.DataFrame(
            {
                "ID": ["1", "2", "3", "4", "5", "6"],
                "Country": [
                    "Austria",
                    "Austria",
                    "France",
                    "France",
                    "United States",
                    "United States",
                ],
                "Price": [40.0, 60.0, 50.0, 70.0, 100.0, 140.0],
                "Total slopes": [20.0, 80.0, 50.0, 200.0, 100.0, 150.0],
                "Highest point": [2000.0, 2600.0, 2200.0, 3200.0, 3000.0, 3500.0],
                "Lowest point": [1200.0, 1400.0, 1500.0, 1200.0, 2000.0, 2300.0],
            }
        )

    def test_summarize_returns_exact_metrics_for_three_variables(self):
        table = summarize(self.sample).set_index("variable")
        self.assertEqual(list(table.index), ["Price", "Total slopes", "Vertical drop"])
        self.assertEqual(table["unit"].tolist(), ["EUR", "km", "m"])
        self.assertEqual(table["n"].tolist(), [6, 6, 6])

        self.assertAlmostEqual(
            table.loc["Price", "mean"], np.mean([40, 60, 50, 70, 100, 140])
        )
        self.assertAlmostEqual(table.loc["Price", "median"], 65.0)
        self.assertAlmostEqual(table.loc["Total slopes", "min"], 20.0)
        self.assertAlmostEqual(table.loc["Total slopes", "max"], 200.0)
        self.assertAlmostEqual(table.loc["Vertical drop", "min"], 700.0)
        self.assertAlmostEqual(table.loc["Vertical drop", "max"], 2000.0)

    def test_summarize_countries_aggregates_remainder(self):
        countries = summarize_countries(self.sample, top_n=2)
        self.assertEqual(len(countries), 3)
        self.assertEqual(countries["resorts"].sum(), 6)
        self.assertAlmostEqual(countries["share_pct"].sum(), 100.0)
        self.assertEqual(countries.iloc[-1]["country"], "Other (1 countries)")

    def test_invalid_inputs_raise_value_error(self):
        cases = [
            ("Price", 0.0),
            ("Total slopes", -5.0),
            ("Highest point", 1000.0),
            ("Country", ""),
            ("ID", "2"),
        ]
        for column, value in cases:
            with self.subTest(column=column, value=value):
                invalid = self.sample.copy()
                invalid.loc[0, column] = value
                with self.assertRaises(ValueError):
                    summarize(invalid)

    def test_plot_writes_png_with_euro_and_km_labels(self):
        for drop_us in (False, True):
            with self.subTest(drop_us=drop_us):
                df = (
                    self.sample[self.sample["Country"] != "United States"].copy()
                    if drop_us
                    else self.sample
                )
                with tempfile.TemporaryDirectory() as tmpdir:
                    out = Path(tmpdir) / "plot.png"
                    fig = plot_price_vs_slopes(df, out)
                    ax = fig.axes[0]
                    self.assertIn("km", ax.get_xlabel())
                    self.assertIn("€", ax.get_ylabel())
                    self.assertTrue(out.exists())
                    self.assertGreater(out.stat().st_size, 0)
