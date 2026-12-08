import unittest
from pathlib import Path

import pandas as pd

from scripts.prepare_sample import COLUMNS, prepare_sample

DATA = Path(__file__).resolve().parents[1] / "data"


class PrepareSampleTest(unittest.TestCase):
    def test_committed_sample_matches_source(self):
        raw = pd.read_csv(
            DATA / "raw" / "resorts.csv", encoding="cp1252", dtype="string"
        )
        sample, audit = prepare_sample(raw)
        self.assertEqual(
            sample.to_csv(index=False),
            (DATA / "processed" / "resorts.csv").read_text(encoding="utf-8"),
        )
        self.assertEqual(audit["resorts"].tolist(), [499, 499, 490, 490, 490, 478])
        self.assertEqual(audit["countries"].tolist(), [38, 38, 37, 37, 37, 25])

    def test_filters_values_before_counting_resorts_per_country(self):
        raw = pd.DataFrame(
            [
                ("01", "A1", "A", 50, 20, 200, 100),
                ("02", "A2", "A", 50, 20, 100, 100),
                ("03", "B1", "B", 50, 20, 200, 100),
                ("04", "B2", "B", 50, 0, 200, 100),
                ("05", "A3", "A", 50, 20, 90, 100),
                ("06", "X", " ", 50, 20, 200, 100),
                ("07", "A4", "A", 50, "inf", 200, 100),
                ("08", "A5", "A", 0, 20, 200, 100),
                ("09", "A6", "A", 50, None, 200, 100),
            ],
            columns=COLUMNS,
        )

        sample, audit = prepare_sample(raw)

        self.assertEqual(sample["ID"].tolist(), ["01", "02"])
        self.assertEqual(audit["excluded"].tolist(), [0, 3, 1, 1, 1, 1])
        raw.loc[1, "ID"] = " 01 "
        with self.assertRaisesRegex(ValueError, "duplicate resort IDs"):
            prepare_sample(raw)
