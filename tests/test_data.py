import unittest
from hashlib import sha256
from pathlib import Path

import pandas as pd


RAW = Path(__file__).resolve().parents[1] / "data" / "raw"


class SourceDataTest(unittest.TestCase):
    def test_snapshot_hashes(self):
        expected = {
            "resorts.csv": "1bd9679ed1a39f80999e680560466e1560978a38049466b84c99738dc3b53d94",
            "data_dictionary.csv": "ec008aa6fc7bd9ef1017f1e1d025bd5d1020987ac60abd24ddaf04baa713fc4f",
        }
        for name, digest in expected.items():
            with self.subTest(file=name):
                self.assertEqual(sha256((RAW / name).read_bytes()).hexdigest(), digest)

    def test_one_row_per_resort_and_documented_columns(self):
        resorts = pd.read_csv(RAW / "resorts.csv", encoding="cp1252")
        dictionary = pd.read_csv(RAW / "data_dictionary.csv", encoding="cp1252")
        fields = dictionary.loc[dictionary["Table"] == "Resorts", "Field"]

        self.assertEqual(resorts.columns.tolist(), fields.tolist())
        self.assertEqual(len(resorts), 499)
        self.assertEqual(resorts["ID"].nunique(), len(resorts))
